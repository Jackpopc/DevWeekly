#!/usr/bin/env python3
"""Scaffold a new DevWeekly 2.0 issue from template and update README.md."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = ROOT / "templates" / "weekly-template.md"
README_PATH = ROOT / "README.md"
LEGACY_ISSUE_COUNT = 37  # DevWeekly 1.0 had 37 issues
INDEX_START = "<!-- WEEKLY_INDEX_START -->"
INDEX_END = "<!-- WEEKLY_INDEX_END -->"


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Create a new DevWeekly 2.0 issue draft and register it in README.md."
    )
    parser.add_argument("--issue", type=int, required=True, help="v2.0 issue number (e.g. 1)")
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="Publish date in YYYY-MM-DD format (default: today)",
    )
    parser.add_argument(
        "--keywords",
        default="AI Agent, Skill, DevTools",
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
    total_num = LEGACY_ISSUE_COUNT + issue_num
    return (
        template.replace("{{ISSUE_NUM}}", str(issue_num))
        .replace("{{TOTAL_NUM}}", str(total_num))
        .replace("{{DATE}}", pub_date)
        .replace("{{KEYWORDS}}", keywords)
    )


def update_readme_index(issue_num: int, pub_date: str, keywords: str, rel_path: str) -> str:
    """Insert the new issue row at the top of the DevWeekly 2.0 index table."""
    readme = README_PATH.read_text(encoding="utf-8")
    if INDEX_START not in readme or INDEX_END not in readme:
        raise ValueError(f"Missing {INDEX_START} / {INDEX_END} markers in README.md")

    before, rest = readme.split(INDEX_START, 1)
    block, after = rest.split(INDEX_END, 1)

    total_num = LEGACY_ISSUE_COUNT + issue_num
    new_row = (
        f"| **v2.0 第 {issue_num} 期**（总第 {total_num} 期） "
        f"| {pub_date} | {keywords} | [阅读本期](./{rel_path}) |"
    )

    lines = [
        line
        for line in block.strip().splitlines()
        if "*筹备中*" not in line
    ]
    # Insert right after the table separator row (| :--- | ...)
    insert_idx = 2 if len(lines) >= 2 else len(lines)
    lines.insert(insert_idx, new_row)
    updated_block = "\n" + "\n".join(lines) + "\n"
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
    readme_content = update_readme_index(
        args.issue, pub_date.isoformat(), args.keywords, rel_path
    )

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
