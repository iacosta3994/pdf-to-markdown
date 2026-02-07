#!/usr/bin/env python3
"""
Clean up OCR artifacts in Markdown files.
- Fixes hyphenated line breaks
- Corrects common OCR character substitutions
- Optional spell checking for remaining errors

Usage:
    python cleanup_ocr.py document.md
    python cleanup_ocr.py ./markdown/ --spellcheck
    python cleanup_ocr.py document.md --dry-run
"""

import argparse
import io
import re
import sys
from pathlib import Path

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace"
    )
    sys.stderr = io.TextIOWrapper(
        sys.stderr.buffer, encoding="utf-8", errors="replace"
    )

# Common OCR substitution errors (pattern -> replacement)
OCR_FIXES = [
    # Character substitutions (I/r confusion)
    (r"\bIe([a-z])", r"re\1"),
    (r"\bIa([a-z])", r"ra\1"),
    (r"([a-z])I([a-z])", r"\1r\2"),
    (r"\bOUI\b", "our"),

    # Common 'c' for 'e' substitutions
    (r"bcen\b", "been"),
    (r"govcrnment", "government"),
    (r"pubiic", "public"),
    (r"spccch", "speech"),
    (r"conccrncd", "concerned"),
    (r"nccd", "need"),
    (r"cnd", "end"),
    (r"\bthc\b", "the"),
    (r"\bThc\b", "The"),
    (r"whcn", "when"),
    (r"thcn", "then"),
    (r"wcre", "were"),
    (r"cvcry", "every"),
    (r"cven", "even"),
    (r"howevcr", "however"),

    # I/r substitutions in common words
    (r"whetheI", "whether"),
    (r"Iecognize", "recognize"),
    (r"Iequire", "require"),
    (r"Ieally", "really"),
    (r"Iealm", "realm"),
    (r"Ieasons", "reasons"),
    (r"Iesult", "result"),
    (r"Ieview", "review"),
    (r"Ielation", "relation"),
    (r"Iesearch", "research"),
    (r"Iest", "rest"),
    (r"Iepresent", "represent"),
    (r"Ieport", "report"),

    # Semicolon used as period
    (r"; ([A-Z][a-z])", r". \1"),
]


def fix_hyphenated_breaks(text):
    """Join words split across lines with hyphens."""
    text = re.sub(r"(\w+)-\s*\n\s*(\w+)", r"\1\2", text)
    text = re.sub(r"(\w+)- ([a-z])", r"\1\2", text)

    # Common word splits where line break became space
    common_splits = [
        (r"informa tion", "information"),
        (r"rela tions", "relations"),
        (r"pub lic", "public"),
        (r"com munication", "communication"),
        (r"organ ization", "organization"),
        (r"under standing", "understanding"),
        (r"per suasion", "persuasion"),
        (r"profes sion", "profession"),
        (r"prac tice", "practice"),
        (r"ap proach", "approach"),
        (r"prob lem", "problem"),
        (r"ac tivity", "activity"),
        (r"im portant", "important"),
        (r"in formation", "information"),
        (r"ad justment", "adjustment"),
        (r"tech niques", "techniques"),
        (r"psy chology", "psychology"),
        (r"be havior", "behavior"),
        (r"so ciety", "society"),
        (r"com pany", "company"),
        (r"ad vertising", "advertising"),
    ]
    for wrong, right in common_splits:
        text = re.sub(wrong, right, text, flags=re.IGNORECASE)

    return text


def apply_ocr_fixes(text):
    """Apply known OCR error corrections."""
    for pattern, replacement in OCR_FIXES:
        text = re.sub(pattern, replacement, text)
    return text


def spell_check_pass(text, aggressive=False):
    """Use spell checker to fix remaining errors."""
    from spellchecker import SpellChecker

    spell = SpellChecker()
    words = re.findall(r"\b[A-Za-z]+\b", text)
    misspelled = spell.unknown(words)

    corrections = {}
    for word in misspelled:
        if len(word) < 4:
            continue
        if word[0].isupper() and word not in ["The", "This", "That", "These", "Those"]:
            if not aggressive:
                continue

        correction = spell.correction(word)
        if correction and correction != word:
            if abs(len(word) - len(correction)) <= 2:
                corrections[word] = correction

    for wrong, right in corrections.items():
        if wrong[0].isupper():
            right = right.capitalize()
        text = re.sub(r"\b" + re.escape(wrong) + r"\b", right, text)

    return text, len(corrections)


def clean_markdown(filepath, dry_run=False, use_spellcheck=False):
    """Clean OCR artifacts in a markdown file."""
    filepath = Path(filepath)
    print(f"\nProcessing: {filepath.name}")
    print("-" * 50)

    with open(filepath, "r", encoding="utf-8") as f:
        original = f.read()

    text = original

    text = fix_hyphenated_breaks(text)
    print("  [1/3] Fixed hyphenated line breaks")

    text = apply_ocr_fixes(text)
    print("  [2/3] Applied OCR character fixes")

    spell_fixes = 0
    if use_spellcheck:
        print("  [3/3] Running spell check (this may take a while)...")
        text, spell_fixes = spell_check_pass(text)
        print(f"        Spell check corrected {spell_fixes} words")
    else:
        print("  [3/3] Spell check skipped (use --spellcheck to enable)")

    if text != original:
        orig_words = set(re.findall(r"\b\w+\b", original))
        new_words = set(re.findall(r"\b\w+\b", text))
        changed = len(orig_words.symmetric_difference(new_words))
        print(f"  Total changes: ~{changed} word variations")

        if not dry_run:
            backup_path = filepath.with_suffix(".md.bak")
            with open(backup_path, "w", encoding="utf-8") as f:
                f.write(original)
            print(f"  Backup: {backup_path.name}")

            with open(filepath, "w", encoding="utf-8") as f:
                f.write(text)
            print("  Saved cleaned version")
        else:
            print("  [DRY RUN - no changes saved]")
    else:
        print("  No changes needed")

    return text != original


def main():
    parser = argparse.ArgumentParser(
        description="Clean up OCR artifacts in Markdown files."
    )
    parser.add_argument(
        "input",
        help="Markdown file or directory containing Markdown files",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without modifying files",
    )
    parser.add_argument(
        "--spellcheck",
        action="store_true",
        help="Enable spell checking (slower, requires pyspellchecker)",
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Don't create .bak backup files",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if input_path.is_file():
        md_files = [input_path]
    elif input_path.is_dir():
        md_files = [
            f
            for f in input_path.rglob("*.md")
            if not f.name.startswith("_") and not f.suffix == ".bak"
        ]
    else:
        print(f"Error: {input_path} is not a valid file or directory")
        sys.exit(1)

    print("=" * 60)
    print("OCR CLEANUP TOOL")
    print("=" * 60)
    print(f"\nFound {len(md_files)} markdown files to process")
    if args.dry_run:
        print("[DRY RUN MODE - no files will be modified]")

    cleaned = 0
    for md_file in md_files:
        if clean_markdown(md_file, dry_run=args.dry_run, use_spellcheck=args.spellcheck):
            cleaned += 1

    print("\n" + "=" * 60)
    print(f"Cleaned {cleaned}/{len(md_files)} files")
    if not args.dry_run and cleaned > 0:
        print("Original files backed up with .bak extension")
    print("=" * 60)


if __name__ == "__main__":
    main()
