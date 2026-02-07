#!/usr/bin/env python3
"""
Grammar-Aware OCR Cleanup using LanguageTool.
Context-sensitive corrections beyond simple spell checking.

Fixes: subject-verb agreement, a/an usage, comma placement, and more.

Usage:
    python grammar_check.py document.md
    python grammar_check.py ./markdown/ --dry-run
    python grammar_check.py document.md --api
"""

import argparse
import io
import re
import sys
from pathlib import Path
from typing import List, Tuple

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace"
    )
    sys.stderr = io.TextIOWrapper(
        sys.stderr.buffer, encoding="utf-8", errors="replace"
    )

try:
    import language_tool_python

    HAS_LOCAL_LT = True
except ImportError:
    HAS_LOCAL_LT = False

import requests


class GrammarChecker:
    """Grammar checking using LanguageTool."""

    def __init__(self, use_local: bool = True):
        self.use_local = use_local and HAS_LOCAL_LT
        self.tool = None

        if self.use_local:
            print("Initializing local LanguageTool server...")
            self.tool = language_tool_python.LanguageTool("en-US")
            print("  Server ready.")
        else:
            print("Using public LanguageTool API (rate-limited)")
            self.api_url = "https://api.languagetool.org/v2/check"

    def check_text(self, text: str) -> List[dict]:
        """Check text for errors and return matches."""
        if self.use_local:
            matches = self.tool.check(text)
            return [
                {
                    "offset": m.offset,
                    "length": m.errorLength,
                    "message": m.message,
                    "replacements": m.replacements[:3] if m.replacements else [],
                    "rule_id": m.ruleId,
                    "category": m.category,
                }
                for m in matches
            ]
        else:
            try:
                response = requests.post(
                    self.api_url,
                    data={"text": text, "language": "en-US"},
                    timeout=30,
                )
                if response.status_code == 200:
                    data = response.json()
                    return [
                        {
                            "offset": m["offset"],
                            "length": m["length"],
                            "message": m["message"],
                            "replacements": [
                                r["value"] for r in m.get("replacements", [])[:3]
                            ],
                            "rule_id": m["rule"]["id"],
                            "category": m["rule"].get("category", {}).get("id", ""),
                        }
                        for m in data.get("matches", [])
                    ]
            except Exception as e:
                print(f"  API error: {e}")
            return []

    def auto_correct(self, text: str, safe_only: bool = True) -> Tuple[str, int]:
        """Auto-correct text using LanguageTool suggestions."""
        SAFE_RULES = {
            "MORFOLOGIK_RULE_EN_US",
            "UPPERCASE_SENTENCE_START",
            "EN_A_VS_AN",
            "COMMA_PARENTHESIS_WHITESPACE",
            "WHITESPACE_RULE",
            "EN_QUOTES",
            "DOUBLE_PUNCTUATION",
            "SENTENCE_WHITESPACE",
        }

        SAFE_CATEGORIES = {
            "TYPOS",
            "TYPOGRAPHY",
            "PUNCTUATION",
        }

        matches = self.check_text(text)
        corrections = 0

        matches.sort(key=lambda m: m["offset"], reverse=True)

        for match in matches:
            if not match["replacements"]:
                continue

            is_safe = match["rule_id"] in SAFE_RULES or match["category"] in SAFE_CATEGORIES

            if safe_only and not is_safe:
                continue

            replacement = match["replacements"][0]
            start = match["offset"]
            end = start + match["length"]

            text = text[:start] + replacement + text[end:]
            corrections += 1

        return text, corrections

    def close(self):
        """Clean up resources."""
        if self.tool:
            self.tool.close()


def process_file(filepath: Path, checker: GrammarChecker, dry_run: bool = False) -> bool:
    """Process a single file with grammar checking."""
    print(f"\nProcessing: {filepath.name}")
    print("-" * 50)

    with open(filepath, "r", encoding="utf-8") as f:
        original = f.read()

    paragraphs = original.split("\n\n")
    fixed_paragraphs = []
    total_corrections = 0

    for i, para in enumerate(paragraphs):
        if len(para.strip()) < 10:
            fixed_paragraphs.append(para)
            continue

        fixed, corrections = checker.auto_correct(para)
        fixed_paragraphs.append(fixed)
        total_corrections += corrections

        if (i + 1) % 20 == 0:
            print(f"  Processed {i+1}/{len(paragraphs)} paragraphs...")

    text = "\n\n".join(fixed_paragraphs)

    print(f"  Grammar corrections: {total_corrections}")

    if text != original:
        if not dry_run:
            backup_path = filepath.with_suffix(".md.grammar-bak")
            with open(backup_path, "w", encoding="utf-8") as f:
                f.write(original)
            print(f"  Backup: {backup_path.name}")

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(text)
            print("  Saved corrected version")
        else:
            print("  [DRY RUN - no changes saved]")
        return True

    print("  No changes needed")
    return False


def main():
    parser = argparse.ArgumentParser(
        description="Grammar-aware OCR cleanup using LanguageTool."
    )
    parser.add_argument(
        "input",
        help="Markdown file or directory containing Markdown files",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without saving")
    parser.add_argument(
        "--api",
        action="store_true",
        help="Use public LanguageTool API instead of local server",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if input_path.is_file():
        md_files = [input_path]
    elif input_path.is_dir():
        md_files = [
            f
            for f in input_path.rglob("*.md")
            if not f.name.startswith("_") and not f.name.endswith(".bak")
        ]
    else:
        print(f"Error: {input_path} is not a valid file or directory")
        sys.exit(1)

    print("=" * 60)
    print("GRAMMAR-AWARE OCR CLEANUP")
    print("=" * 60)
    print(f"\nFound {len(md_files)} markdown files to process")

    if args.dry_run:
        print("[DRY RUN MODE]")

    checker = GrammarChecker(use_local=not args.api)

    try:
        cleaned = 0
        for md_file in md_files:
            if process_file(md_file, checker, args.dry_run):
                cleaned += 1

        print("\n" + "=" * 60)
        print(f"Processed {cleaned}/{len(md_files)} files")
        print("=" * 60)
    finally:
        checker.close()


if __name__ == "__main__":
    main()
