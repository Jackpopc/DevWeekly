#!/usr/bin/env python3
"""Scaffold a new DevWeekly issue from template and update monthly index in README.md."""

from __future__ import annotations

import argparse
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = ROOT / "templates" / "weekly-template.md"
README_PATH = ROOT / "README.md"
INDEX_START = "<!-- WEEKLY_INDEX_START -->"
INDEX_END = "<!-- WEEKLY_INDEX_END -->"


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Create a new DevWeekly issue draft and register it in README.md."
    )
    parser.add_argument("--issue", type=int, required=True, help="Issue number (e.g. 12)")
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Publish date in YYYY-MM-DD format (default: today)",
    )
    parser.add_argument(
        "--keywords",
        default="Agent Skills, MCP, AI Coding",
        help="Comma-separated keywords for the issue",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without writing files",
    )
    return parser.parse_args()


def render_issue(issue_num: int, pub_date: str, keywords: str) -> str:
    """Render issue markdown content from templates/weekly-template.md."""
    template = TEMPLATE_PATH.read_text(encoding="utf-8")
    return (
        template.replace("{{ISSUE_NUM}}", str(issue_num))
        .replace("{{DATE}}", pub_date)
        .replace("{{KEYWORDS}}", keywords)
    )


def update_readme_index(issue_num: int, pub_date: date, keywords: str, rel_path: str) -> str:
    """Insert the new issue row under its corresponding month section in README.md."""
    readme = README_PATH.read_text(encoding="utf-8")
    if INDEX_START not in readme or INDEX_END not in readme:
        raise ValueError(f"Missing {INDEX_START} / {INDEX_END} markers in README.md")

    before, rest = readme.split(INDEX_START, 1)
    block, after = rest.split(INDEX_END, 1)

    month_heading = f"### {pub_date.month}月"
    new_row = f"| **第 {issue_num} 期** | {pub_date.isoformat()} | {keywords} | [阅读本期](./{rel_path}) |"
    table_header = [
        "| 期数 | 发布日期 | 本期核心看点 / 关键词 | 传送门 |",
        "| :--- | :---: | :--- | :---: |",
    ]

    sections: dict[int, list[str]] = {}
    current_month: int | None = None
    for line in block.strip().splitlines():
        m = re.match(r"^###\s*(\d{1,2})月\s*$", line.strip())
        if m:
            current_month = int(m.group(1))
            sections.setdefault(current_month, [])
        elif current_month is not None and line.strip().startswith("|"):
            sections[current_month].append(line)

    if pub_date.month not in sections or len(sections[pub_date.month]) < 2:
        sections[pub_date.month] = list(table_header)

    rows = sections[pub_date.month]
    if not any(rel_path in r for r in rows):
        rows.insert(2, new_row)

    rendered_sections: list[str] = []
    for m in sorted(sections.keys(), reverse=True):
        rendered_sections.append(f"### {m}月")
        rendered_sections.append("")
        rendered_sections.extend(sections[m])
        rendered_sections.append("")

    updated_block = "\n" + "\n".join(rendered_sections)
    return f"{before}{INDEX_START}{updated_block}{INDEX_END}{after}"


def main() -> None:
    """Entry point for scaffolding a new weekly issue."""
    args = parse_args()
    pub_date = date.fromisoformat(args.date)
    year_dir = ROOT / "weekly" / str(pub_date.year)
    target_path = year_dir / f"{pub_date.isoformat()}-weekly.md"
    rel_path = target_path.relative_to(ROOT).as_posix()

    if target_path.exists():
        raise FileExistsError(f"Issue file already exists: {target_path}")

    issue_content = render_issue(args.issue, pub_date.isoformat(), args.keywords)
    readme_content = update_readme_index(args.issue, pub_date, args.keywords, rel_path)

    if args.dry_run:
        print(f"[DRY RUN] Would create: {target_path}")
        print(f"[DRY RUN] Would update: {README_PATH}")
        return

    year_dir.mkdir(parents=True, exist_ok=True)
    target_path.write_text(issue_content, encoding="utf-8")
    README_PATH.write_text(readme_content, encoding="utf-8")
    print(f"Created {target_path}")
    print(f"Updated {README_PATH}")


if __name__ == "__main__":
    main()
