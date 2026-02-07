#!/usr/bin/env python3
"""
Enhanced OCR Cleanup Tool v2.0
- Embedded page header/number removal
- Paragraph break detection
- Section header detection
- List formatting
- LLM-assisted cleanup (optional, uses Ollama)
- Grammar/punctuation fixes

Usage:
    python cleanup_enhanced.py document.md
    python cleanup_enhanced.py ./markdown/ --quick
    python cleanup_enhanced.py document.md --full
    python cleanup_enhanced.py document.md --dry-run --spellcheck
"""

import argparse
import io
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import requests

try:
    from spellchecker import SpellChecker

    HAS_SPELLCHECKER = True
except ImportError:
    HAS_SPELLCHECKER = False

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace"
    )
    sys.stderr = io.TextIOWrapper(
        sys.stderr.buffer, encoding="utf-8", errors="replace"
    )


@dataclass
class CleanupConfig:
    """Configuration for cleanup operations."""

    fix_characters: bool = True
    fix_hyphenation: bool = True
    fix_punctuation: bool = True
    remove_page_headers: bool = True
    detect_paragraphs: bool = True
    detect_headers: bool = True
    format_lists: bool = True
    use_spellcheck: bool = False
    use_llm: bool = False
    llm_model: str = "llama3.2"
    dry_run: bool = False


# Extended OCR character substitution patterns
OCR_FIXES = [
    # Capital I misread as lowercase l or vice versa
    (r"\bIe([a-z])", r"re\1"),
    (r"\bIa([a-z])", r"ra\1"),
    (r"([a-z])I([a-z])", r"\1r\2"),
    (r"\bpIO", r"pro"),
    (r"\bOI\b", "or"),
    (r"\bOT\b", "or"),
    # Common 'c' for 'e' substitutions
    (r"\bthc\b", "the"),
    (r"\bThc\b", "The"),
    (r"bcen\b", "been"),
    (r"govcrnment", "government"),
    (r"thcn\b", "then"),
    (r"whcn\b", "when"),
    (r"wcre\b", "were"),
    (r"thcir\b", "their"),
    (r"thcse\b", "these"),
    (r"cvcry\b", "every"),
    (r"cven\b", "even"),
    (r"howevcr\b", "however"),
    (r"nccd\b", "need"),
    (r"beforc\b", "before"),
    (r"wherc\b", "where"),
    (r"therc\b", "there"),
    (r"othcr\b", "other"),
    (r"undcr\b", "under"),
    (r"ovcr\b", "over"),
    (r"nevcr\b", "never"),
    (r"lettcr\b", "letter"),
    (r"mattcr\b", "matter"),
    (r"bettcr\b", "better"),
    (r"aftcr\b", "after"),
    # Dollar sign for apostrophe
    (r"(\w)\$s\b", r"\1's"),
    (r"(\w)\$ ", r"\1's "),
    # Tilde for dash
    (r" ~", " \u2014"),
    (r"~", "\u2014"),
    # Number substitutions
    (r"\b0n\b", "on"),
    (r"\b0f\b", "of"),
    (r"\b0r\b", "or"),
    (r"\b1n\b", "in"),
    (r"([a-z])1([a-z])", r"\1l\2"),
    # Common word fixes
    (r"\bpubiic\b", "public"),
    (r"\bspccch\b", "speech"),
    (r"\bconccrncd\b", "concerned"),
    (r"\bwhcther\b", "whether"),
    (r"\bIequire", "require"),
    (r"\bIecognize", "recognize"),
    (r"\bIeally", "really"),
    (r"\bIesult", "result"),
    (r"\bIeport", "report"),
    (r"\bIelation", "relation"),
    (r"\bIesearch", "research"),
    (r"\bIepresent", "represent"),
    # Punctuation fixes
    (r"; ([A-Z])", r". \1"),
    (r": ([a-z])", r", \1"),
    (r"\. ,", "."),
    (r" \.([A-Z])", r". \1"),
]

# Page header patterns to remove
PAGE_HEADER_PATTERNS = [
    r"\d{1,3}\s+[A-Z][a-z]+\s+[A-Z][a-z]+\s+[A-Z][a-z]+\s*",  # "123 Title Words Here"
    r"[A-Z][a-z]+\s+[A-Z][a-z]+\s+\d{1,3}\s*",  # "Title Words 123"
]


def fix_hyphenated_breaks(text: str) -> str:
    """Join words split across lines with hyphens."""
    text = re.sub(r"(\w+)-\s*\n\s*(\w+)", r"\1\2", text)
    text = re.sub(r"(\w+)- ([a-z])", r"\1\2", text)

    common_splits = [
        "informa tion",
        "rela tions",
        "pub lic",
        "com munication",
        "organ ization",
        "under standing",
        "per suasion",
        "profes sion",
        "prac tice",
        "ap proach",
        "prob lem",
        "ac tivity",
        "im portant",
        "ad justment",
        "tech niques",
        "psy chology",
        "be havior",
        "so ciety",
        "com pany",
        "ad vertising",
        "in stitution",
        "con sideration",
        "ex perience",
        "op portunity",
        "par ticular",
        "in dividual",
        "de velopment",
        "gov ernment",
        "in fluence",
    ]
    for split in common_splits:
        fixed = split.replace(" ", "")
        text = re.sub(split, fixed, text, flags=re.IGNORECASE)

    return text


def apply_ocr_fixes(text: str) -> str:
    """Apply known OCR error corrections."""
    for pattern, replacement in OCR_FIXES:
        text = re.sub(pattern, replacement, text)
    return text


def remove_page_headers(text: str) -> str:
    """Remove embedded page numbers and running headers."""
    for pattern in PAGE_HEADER_PATTERNS:
        text = re.sub(pattern, "", text)
    text = re.sub(r"^\s*\d{1,3}\s*$", "", text, flags=re.MULTILINE)
    return text


def fix_punctuation_spacing(text: str) -> str:
    """Fix common punctuation and spacing issues."""
    text = re.sub(r"([^\n]) {2,}([^\n])", r"\1 \2", text)
    text = re.sub(r" ([,.:;!?])", r"\1", text)
    text = re.sub(r"([,.:;!?])([A-Za-z])", r"\1 \2", text)
    return text


def detect_and_format_headers(text: str) -> str:
    """Detect potential section headers and format as Markdown."""
    lines = text.split("\n")
    result = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            result.append(line)
            continue

        is_header = False
        header_level = "###"

        if stripped.isupper() and len(stripped) < 60 and len(stripped.split()) <= 6:
            is_header = True
            stripped = stripped.title()

        if re.match(
            r"^(Chapter|Part|Section)\s+[IVXLCDM\d]+", stripped, re.IGNORECASE
        ):
            is_header = True
            header_level = "##"

        if re.match(r"^[IVXLCDM\d]+\.\s+[A-Z]", stripped):
            is_header = True

        if is_header:
            if result and result[-1].strip():
                result.append("")
            result.append(f"{header_level} {stripped}")
            result.append("")
        else:
            result.append(line)

    return "\n".join(result)


def detect_and_format_lists(text: str) -> str:
    """Detect list-like patterns and format as Markdown lists."""
    lines = text.split("\n")
    result = []

    for line in lines:
        stripped = line.strip()

        numbered_match = re.match(r"^(\d+)[.)\]]\s*(.+)", stripped)
        if numbered_match:
            num, content = numbered_match.groups()
            result.append(f"{num}. {content}")
            continue

        lettered_match = re.match(r"^([a-z])[.)\]]\s*(.+)", stripped)
        if lettered_match:
            _, content = lettered_match.groups()
            result.append(f"   - {content}")
            continue

        if stripped.startswith(("- ", "\u2022 ", "* ")):
            result.append(f"- {stripped[2:]}")
            continue

        result.append(line)

    return "\n".join(result)


def improve_paragraph_breaks(text: str) -> str:
    """Add paragraph breaks where they're likely missing."""
    transition_starters = [
        "However",
        "Moreover",
        "Furthermore",
        "Therefore",
        "Thus",
        "Nevertheless",
        "In addition",
        "On the other hand",
        "Similarly",
        "For example",
        "For instance",
        "In fact",
        "Indeed",
        "First",
        "Second",
        "Third",
        "Finally",
        "In conclusion",
        "To summarize",
    ]

    pattern = r"([.!?])\s+(" + "|".join(transition_starters) + r")"
    text = re.sub(pattern, r"\1\n\n\2", text)
    return text


def query_ollama(prompt: str, model: str = "llama3.2", max_tokens: int = 2000) -> Optional[str]:
    """Query local Ollama instance for text processing."""
    try:
        response = requests.post(
            "http://localhost:11434/api/generate",
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {"num_predict": max_tokens},
            },
            timeout=60,
        )
        if response.status_code == 200:
            return response.json().get("response", "")
    except Exception as e:
        print(f"  Warning: Ollama query failed: {e}")
    return None


def llm_fix_paragraph(paragraph: str, model: str = "llama3.2") -> str:
    """Use LLM to fix OCR errors in a paragraph."""
    if len(paragraph) < 50:
        return paragraph

    prompt = f"""Fix OCR errors in this text. Only fix obvious errors, don't change meaning or style.
Return ONLY the corrected text, no explanations.

Text: {paragraph}

Corrected:"""

    result = query_ollama(prompt, model)
    if result and len(result) > len(paragraph) * 0.5:
        return result.strip()
    return paragraph


def spell_check_pass(text: str, aggressive: bool = False) -> Tuple[str, int]:
    """Use spell checker to fix remaining errors."""
    if not HAS_SPELLCHECKER:
        return text, 0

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


def clean_markdown(filepath: Path, config: CleanupConfig) -> bool:
    """Clean OCR artifacts in a markdown file."""
    print(f"\nProcessing: {filepath.name}")
    print("-" * 50)

    with open(filepath, "r", encoding="utf-8") as f:
        original = f.read()

    text = original
    steps_done = 0
    total_steps = sum(
        [
            config.fix_hyphenation,
            config.fix_characters,
            config.fix_punctuation,
            config.remove_page_headers,
            config.detect_paragraphs,
            config.detect_headers,
            config.format_lists,
            config.use_spellcheck,
            config.use_llm,
        ]
    )

    def step(name: str):
        nonlocal steps_done
        steps_done += 1
        print(f"  [{steps_done}/{total_steps}] {name}")

    if config.fix_hyphenation:
        text = fix_hyphenated_breaks(text)
        step("Fixed hyphenated line breaks")

    if config.fix_characters:
        text = apply_ocr_fixes(text)
        step("Applied OCR character fixes")

    if config.fix_punctuation:
        text = fix_punctuation_spacing(text)
        step("Fixed punctuation spacing")

    if config.remove_page_headers:
        text = remove_page_headers(text)
        step("Removed embedded page headers")

    if config.detect_paragraphs:
        text = improve_paragraph_breaks(text)
        step("Improved paragraph breaks")

    if config.detect_headers:
        text = detect_and_format_headers(text)
        step("Detected and formatted headers")

    if config.format_lists:
        text = detect_and_format_lists(text)
        step("Formatted lists")

    if config.use_spellcheck:
        step("Running spell check...")
        text, spell_fixes = spell_check_pass(text)
        print(f"        Corrected {spell_fixes} words")

    if config.use_llm:
        step("Running LLM-assisted cleanup (this may take a while)...")
        paragraphs = text.split("\n\n")
        fixed_paragraphs = []
        for i, para in enumerate(paragraphs):
            if i % 10 == 0:
                print(f"        Processing paragraph {i+1}/{len(paragraphs)}")
            fixed_paragraphs.append(llm_fix_paragraph(para, config.llm_model))
        text = "\n\n".join(fixed_paragraphs)

    if text != original:
        orig_words = set(re.findall(r"\b\w+\b", original))
        new_words = set(re.findall(r"\b\w+\b", text))
        changed = len(orig_words.symmetric_difference(new_words))
        print(f"  Total changes: ~{changed} word variations")

        if not config.dry_run:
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
        description="Enhanced OCR cleanup with header detection, list formatting, and LLM support."
    )
    parser.add_argument(
        "input",
        help="Markdown file or directory containing Markdown files",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without saving")
    parser.add_argument("--quick", action="store_true", help="Only basic fixes (characters, hyphenation)")
    parser.add_argument("--spellcheck", action="store_true", help="Enable spell checking")
    parser.add_argument("--llm", action="store_true", help="Enable LLM-assisted cleanup (requires Ollama)")
    parser.add_argument("--llm-model", default="llama3.2", help="Ollama model for LLM cleanup (default: llama3.2)")
    parser.add_argument("--full", action="store_true", help="Enable all features including LLM")
    args = parser.parse_args()

    config = CleanupConfig()
    config.dry_run = args.dry_run
    config.use_spellcheck = args.spellcheck
    config.use_llm = args.llm
    config.llm_model = args.llm_model

    if args.quick:
        config.detect_headers = False
        config.detect_paragraphs = False
        config.format_lists = False

    if args.full:
        config.use_spellcheck = True
        config.use_llm = True

    input_path = Path(args.input)
    if input_path.is_file():
        md_files = [input_path]
    elif input_path.is_dir():
        md_files = [
            f
            for f in input_path.rglob("*.md")
            if not f.name.startswith("_")
            and not f.name.endswith(".bak")
        ]
    else:
        print(f"Error: {input_path} is not a valid file or directory")
        sys.exit(1)

    print("=" * 60)
    print("ENHANCED OCR CLEANUP TOOL v2.0")
    print("=" * 60)
    print(f"\nFound {len(md_files)} markdown files to process")
    print(f"\nConfig:")
    print(f"  Character fixes: {config.fix_characters}")
    print(f"  Page header removal: {config.remove_page_headers}")
    print(f"  Header detection: {config.detect_headers}")
    print(f"  List formatting: {config.format_lists}")
    print(f"  Spell check: {config.use_spellcheck}")
    print(f"  LLM cleanup: {config.use_llm}")
    if config.dry_run:
        print("\n[DRY RUN MODE - no files will be modified]")

    cleaned = 0
    for md_file in md_files:
        if clean_markdown(md_file, config):
            cleaned += 1

    print("\n" + "=" * 60)
    print(f"Cleaned {cleaned}/{len(md_files)} files")
    if not config.dry_run and cleaned > 0:
        print("Original files backed up with .bak extension")
    print("=" * 60)


if __name__ == "__main__":
    main()
