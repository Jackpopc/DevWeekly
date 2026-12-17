#!/usr/bin/env python3
"""Collect high-signal weekly candidates for DevWeekly 2.0.

Uses Python standard library only. Fetches GitHub trending/new repos,
Hacker News discussions, curated RSS/Atom feeds, and repo Issue submissions,
deduplicates against previously published issues, and writes a reviewable
candidate checklist to drafts/YYYY-MM-DD-candidates.md.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCES_PATH = ROOT / "scripts" / "sources.json"
DRAFTS_DIR = ROOT / "drafts"
USER_AGENT = "DevWeekly-Curator/2.0 (+https://github.com/Jackpopc/DevWeekly)"


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Collect DevWeekly 2.0 candidates from curated sources."
    )
    parser.add_argument(
        "--days",
        type=int,
        default=None,
        help="Lookback window in days (overrides sources.json)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output markdown path (default: drafts/YYYY-MM-DD-candidates.md)",
    )
    return parser.parse_args()


def http_get_json(url: str, headers: dict[str, str] | None = None) -> Any:
    """Fetch JSON from URL with graceful error handling."""
    req_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def http_get_text(url: str) -> str:
    """Fetch UTF-8 text/XML from URL."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="replace")


def load_published_urls() -> set[str]:
    """Scan weekly/ and docs/ to collect already-published URLs for deduplication."""
    urls: set[str] = set()
    url_pattern = re.compile(r"https?://[^\s)\]>\"']+")
    for folder in (ROOT / "weekly", ROOT / "docs"):
        if not folder.exists():
            continue
        for md_file in folder.rglob("*.md"):
            text = md_file.read_text(encoding="utf-8", errors="ignore")
            for match in url_pattern.findall(text):
                urls.add(match.rstrip("/").lower())
    return urls


def github_headers() -> dict[str, str]:
    """Build GitHub API headers, using GITHUB_TOKEN if set."""
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def fetch_github_candidates(
    queries: list[dict[str, Any]], days_back: int, seen_urls: set[str]
) -> dict[str, list[dict[str, Any]]]:
    """Fetch recent high-growth repositories from GitHub Search API."""
    since_date = (datetime.now(timezone.utc) - timedelta(days=days_back)).strftime("%Y-%m-%d")
    grouped: dict[str, list[dict[str, Any]]] = {}
    headers = github_headers()

    for item in queries:
        section = item["section"]
        min_stars = item.get("min_stars", 10)
        limit = item.get("limit", 8)
        q_parts = [item["query"], f"pushed:>={since_date}", f"stars:>={min_stars}"]
        if item.get("created_days_back"):
            created_since = (
                datetime.now(timezone.utc) - timedelta(days=item["created_days_back"])
            ).strftime("%Y-%m-%d")
            q_parts.append(f"created:>={created_since}")
        q = " ".join(q_parts)
        encoded_q = urllib.parse.quote(q)
        url = (
            f"https://api.github.com/search/repositories"
            f"?q={encoded_q}&sort=stars&order=desc&per_page={limit}"
        )
        try:
            data = http_get_json(url, headers=headers)
        except urllib.error.HTTPError as exc:
            print(f"[WARN] GitHub query '{item['label']}' failed: HTTP {exc.code}")
            continue
        except Exception as exc:
            print(f"[WARN] GitHub query '{item['label']}' error: {exc}")
            continue

        bucket = grouped.setdefault(section, [])
        for repo in data.get("items", []):
            html_url = repo["html_url"].rstrip("/")
            if html_url.lower() in seen_urls:
                continue
            seen_urls.add(html_url.lower())
            bucket.append(
                {
                    "name": repo["full_name"],
                    "url": html_url,
                    "stars": repo.get("stargazers_count", 0),
                    "language": repo.get("language") or "Unknown",
                    "description": (repo.get("description") or "").strip().replace("\n", " "),
                    "label": item["label"],
                }
            )
        time.sleep(0.5)
    return grouped


def fetch_hacker_news(
    config: dict[str, Any], days_back: int, seen_urls: set[str]
) -> list[dict[str, Any]]:
    """Fetch high-point AI/Dev stories from Hacker News Algolia API."""
    since_ts = int((datetime.now(timezone.utc) - timedelta(days=days_back)).timestamp())
    min_points = config.get("min_points", 40)
    limit = config.get("limit_per_query", 6)
    results: list[dict[str, Any]] = []

    for query in config.get("queries", []):
        encoded_q = urllib.parse.quote(query)
        url = (
            f"https://hn.algolia.com/api/v1/search"
            f"?query={encoded_q}&tags=story"
            f"&numericFilters=created_at_i>{since_ts},points>{min_points}"
            f"&hitsPerPage={limit}"
        )
        try:
            data = http_get_json(url)
        except Exception as exc:
            print(f"[WARN] HN query '{query}' error: {exc}")
            continue

        for hit in data.get("hits", []):
            story_url = (hit.get("url") or f"https://news.ycombinator.com/item?id={hit['objectID']}").rstrip("/")
            if story_url.lower() in seen_urls:
                continue
            seen_urls.add(story_url.lower())
            results.append(
                {
                    "title": hit.get("title", "Untitled"),
                    "url": story_url,
                    "hn_url": f"https://news.ycombinator.com/item?id={hit['objectID']}",
                    "points": hit.get("points", 0),
                    "comments": hit.get("num_comments", 0),
                    "query": query,
                }
            )
    results.sort(key=lambda x: x["points"], reverse=True)
    return results


def parse_rss_date(raw: str | None) -> datetime | None:
    """Parse RFC 822 or ISO 8601 feed timestamps."""
    if not raw:
        return None
    raw = raw.strip()
    try:
        dt = parsedate_to_datetime(raw)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def fetch_rss_feeds(
    feeds: list[dict[str, Any]], days_back: int, seen_urls: set[str]
) -> list[dict[str, Any]]:
    """Fetch recent posts from curated RSS/Atom feeds."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days_back)
    articles: list[dict[str, Any]] = []

    for feed in feeds:
        name = feed["name"]
        limit = feed.get("limit", 5)
        try:
            xml_text = http_get_text(feed["url"])
            root = ET.fromstring(xml_text)
        except Exception as exc:
            print(f"[WARN] RSS '{name}' failed: {exc}")
            continue

        count = 0
        # Handle both RSS (<item>) and Atom (<entry>)
        entries = root.findall(".//item")
        is_atom = False
        if not entries:
            entries = root.findall(".//{http://www.w3.org/2005/Atom}entry")
            is_atom = True

        for entry in entries:
            if count >= limit:
                break
            if is_atom:
                title_el = entry.find("{http://www.w3.org/2005/Atom}title")
                link_el = entry.find("{http://www.w3.org/2005/Atom}link")
                date_el = entry.find("{http://www.w3.org/2005/Atom}updated") or entry.find(
                    "{http://www.w3.org/2005/Atom}published"
                )
                link = link_el.attrib.get("href", "") if link_el is not None else ""
            else:
                title_el = entry.find("title")
                link_el = entry.find("link")
                date_el = entry.find("pubDate")
                link = (link_el.text or "").strip() if link_el is not None else ""

            title = (title_el.text or "Untitled").strip() if title_el is not None else "Untitled"
            pub_dt = parse_rss_date(date_el.text if date_el is not None else None)
            if pub_dt and pub_dt < cutoff:
                continue

            norm_link = link.rstrip("/").lower()
            if not norm_link or norm_link in seen_urls:
                continue
            seen_urls.add(norm_link)
            articles.append(
                {
                    "source": name,
                    "title": title.replace("\n", " "),
                    "url": link,
                    "date": pub_dt.strftime("%Y-%m-%d") if pub_dt else "recent",
                }
            )
            count += 1
    return articles


def fetch_repo_issues(repo: str) -> list[dict[str, Any]]:
    """Fetch open recommendation issues from the repository."""
    url = f"https://api.github.com/repos/{repo}/issues?state=open&labels=recommendation&per_page=20"
    try:
        data = http_get_json(url, headers=github_headers())
        return [
            {
                "number": issue["number"],
                "title": issue["title"],
                "url": issue["html_url"],
                "user": issue["user"]["login"],
            }
            for issue in data
            if "pull_request" not in issue
        ]
    except Exception as exc:
        print(f"[WARN] Repo issues fetch failed: {exc}")
        return []


def render_markdown(
    today_str: str,
    days_back: int,
    github_grouped: dict[str, list[dict[str, Any]]],
    hn_items: list[dict[str, Any]],
    rss_items: list[dict[str, Any]],
    issues: list[dict[str, Any]],
) -> str:
    """Format collected candidates into a reviewable Markdown checklist."""
    lines = [
        f"# DevWeekly 2.0 候选池（{today_str}）",
        "",
        f"> 统计窗口：过去 {days_back} 天 ｜ 已自动过滤往期已收录链接。请勾选 `[x]` 保留项目，再交由 AI 精读整理成正式周刊。",
        "",
    ]

    if issues:
        lines.extend(["## 📮 社区 Issue 投稿", ""])
        for issue in issues:
            lines.append(
                f"- [ ] **#{issue['number']} [{issue['title']}]({issue['url']})** (by @{issue['user']})"
            )
        lines.append("")

    for section, items in github_grouped.items():
        lines.extend([f"## {section}", ""])
        if not items:
            lines.append("- *暂无新增候选*")
        for item in items:
            desc = item["description"] or "暂无简介"
            lines.append(
                f"- [ ] **[{item['name']}]({item['url']})** "
                f"`{item['label']}` `{item['language']}` `★ {item['stars']}` — {desc}"
            )
        lines.append("")

    lines.extend(["## 💡 洞见与好文候选（RSS & Hacker News）", ""])
    if rss_items:
        lines.append("### 精选博客 / 专栏")
        lines.append("")
        for art in rss_items:
            lines.append(
                f"- [ ] **[{art['title']}]({art['url']})** `{art['source']}` `{art['date']}`"
            )
        lines.append("")

    if hn_items:
        lines.append("### Hacker News 热议")
        lines.append("")
        for hn in hn_items:
            lines.append(
                f"- [ ] **[{hn['title']}]({hn['url']})** "
                f"(`▲ {hn['points']}` · [{hn['comments']} 评论]({hn['hn_url']}))"
            )
        lines.append("")

    lines.extend(
        [
            "## 🐦 X（Twitter）大佬动态补充位",
            "",
            "- [ ] *可由 `devweekly-curator` Skill 通过联网检索补充本周 Anthropic / OpenAI / 开源作者高赞思考*",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    """Entry point."""
    args = parse_args()
    config = json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    days_back = args.days or config.get("days_back", 7)
    today_str = datetime.now().strftime("%Y-%m-%d")

    seen_urls = load_published_urls()
    github_grouped = fetch_github_candidates(
        config.get("github_queries", []), days_back, seen_urls
    )
    hn_items = fetch_hacker_news(config.get("hacker_news", {}), days_back, seen_urls)
    rss_items = fetch_rss_feeds(config.get("rss_feeds", []), days_back, seen_urls)
    issues = fetch_repo_issues(config.get("github_repo_issues", "Jackpopc/DevWeekly"))

    output_path = Path(args.output) if args.output else DRAFTS_DIR / f"{today_str}-candidates.md"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    content = render_markdown(today_str, days_back, github_grouped, hn_items, rss_items, issues)
    output_path.write_text(content, encoding="utf-8")
    print(f"Generated candidate pool: {output_path}")


if __name__ == "__main__":
    main()
