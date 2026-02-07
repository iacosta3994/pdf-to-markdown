#!/usr/bin/env python3
"""
Fast LLM-Assisted OCR Cleanup with Safe Batching.

Uses a local Ollama model to intelligently fix OCR errors that
regex patterns miss. Batches paragraphs for speed and validates
all output to prevent text loss.

Usage:
    python llm_cleanup.py document.md
    python llm_cleanup.py ./markdown/ --batch-size 3
    python llm_cleanup.py document.md --dry-run
    python llm_cleanup.py document.md --model mistral
"""

import argparse
import io
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import requests

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace", line_buffering=True
    )
    sys.stderr = io.TextIOWrapper(
        sys.stderr.buffer, encoding="utf-8", errors="replace", line_buffering=True
    )

OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "llama3.2"


@dataclass
class Stats:
    """Track processing statistics."""

    total_paragraphs: int = 0
    batched_success: int = 0
    single_fallback: int = 0
    unchanged: int = 0
    failed: int = 0
    total_time: float = 0

    def summary(self) -> str:
        return f"""
Processing Statistics:
  Total paragraphs: {self.total_paragraphs}
  Batched (fast):   {self.batched_success}
  Single fallback:  {self.single_fallback}
  Unchanged:        {self.unchanged}
  Failed:           {self.failed}
  Total time:       {self.total_time:.1f}s
  Avg per para:     {self.total_time/max(1,self.total_paragraphs):.2f}s
"""


def llm_request(prompt: str, model: str, timeout: int = 120) -> Optional[str]:
    """Send request to Ollama and return response."""
    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": model,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.1,
                    "num_predict": 4096,
                },
            },
            timeout=timeout,
        )
        if response.status_code == 200:
            return response.json().get("response", "").strip()
    except Exception as e:
        print(f"    LLM error: {e}", flush=True)
    return None


def fix_single_paragraph(text: str, model: str) -> str:
    """Fix OCR errors in a single paragraph using LLM."""
    if len(text.strip()) < 30:
        return text

    prompt = f"""Fix OCR errors in this text. Return ONLY the corrected text.

CRITICAL RULES:
- Do NOT add notes, comments, or explanations
- Do NOT list what you changed
- ONLY return the fixed text, nothing else

Common OCR errors: missing spaces (ofthe->of the), wrong letters (rn->m, cl->d), smart quotes.

Text: {text}

Output the corrected text only:"""

    result = llm_request(prompt, model)
    if result and 0.7 < len(result) / len(text) < 1.5:
        return result
    return text


def fix_batch(paragraphs: List[str], batch_num: int, total_batches: int, model: str) -> List[str]:
    """Fix OCR errors in a batch of paragraphs."""
    if all(len(p.strip()) < 30 for p in paragraphs):
        return paragraphs

    numbered = []
    for i, para in enumerate(paragraphs, 1):
        numbered.append(f"<<<{i}>>>\n{para}")

    batch_text = "\n\n".join(numbered)

    prompt = f"""Fix OCR errors in each numbered section below. Keep the <<<N>>> markers exactly as shown.

CRITICAL RULES:
- Return ONLY the corrected text with markers
- Do NOT add notes, comments, explanations, or lists of changes
- Preserve the exact structure, just fix spelling/OCR errors

Common OCR errors to fix:
- Missing spaces: "ofthe" -> "of the", "tothe" -> "to the"
- Letter substitutions: "rn" -> "m", "cl" -> "d", "li" -> "h"
- Smart quotes and dashes

{batch_text}

Return the corrected text with all <<<N>>> markers preserved:"""

    result = llm_request(prompt, model, timeout=180)

    if not result:
        print(f"    Batch {batch_num}/{total_batches}: LLM failed, falling back to single")
        return [fix_single_paragraph(p, model) for p in paragraphs]

    fixed = []
    for i in range(1, len(paragraphs) + 1):
        pattern = f"<<<{i}>>>\n?(.*?)(?=<<<{i+1}>>>|$)"
        match = re.search(pattern, result, re.DOTALL)
        if match:
            fixed.append(match.group(1).strip())
        else:
            fixed.append(None)

    missing = [i for i, f in enumerate(fixed) if f is None]
    if missing:
        print(f"    Batch {batch_num}/{total_batches}: Missing paragraphs {missing}, falling back")
        for i in missing:
            fixed[i] = fix_single_paragraph(paragraphs[i], model)
        return fixed

    for i, (orig, new) in enumerate(zip(paragraphs, fixed)):
        if len(orig) > 30:
            ratio = len(new) / len(orig)
            if not (0.6 < ratio < 1.6):
                print(f"    Para {i+1} length suspicious ({ratio:.1f}x), using single")
                fixed[i] = fix_single_paragraph(orig, model)

    return fixed


def process_file(filepath: Path, batch_size: int = 5, dry_run: bool = False, model: str = DEFAULT_MODEL) -> Stats:
    """Process a file with batched LLM cleanup."""
    stats = Stats()
    start_time = time.time()

    print(f"\nProcessing: {filepath.name}")
    print("=" * 60)

    with open(filepath, "r", encoding="utf-8") as f:
        original = f.read()

    paragraphs = original.split("\n\n")
    stats.total_paragraphs = len(paragraphs)

    print(f"Total paragraphs: {stats.total_paragraphs}")
    print(f"Batch size: {batch_size}")
    print(f"Estimated batches: {(stats.total_paragraphs + batch_size - 1) // batch_size}")
    print()

    fixed_paragraphs = []
    total_batches = (len(paragraphs) + batch_size - 1) // batch_size

    for batch_idx in range(0, len(paragraphs), batch_size):
        batch_num = batch_idx // batch_size + 1
        batch = paragraphs[batch_idx : batch_idx + batch_size]

        progress = batch_idx / len(paragraphs) * 100
        elapsed = time.time() - start_time
        if batch_idx > 0:
            eta = elapsed / batch_idx * (len(paragraphs) - batch_idx)
            eta_str = f"ETA: {eta/60:.1f}min"
        else:
            eta_str = "ETA: calculating..."

        print(f"  Batch {batch_num}/{total_batches} ({progress:.0f}%) - {eta_str}", flush=True)

        substantial = [p for p in batch if len(p.strip()) >= 30]
        if not substantial:
            fixed_paragraphs.extend(batch)
            stats.unchanged += len(batch)
            continue

        batch_start = time.time()
        fixed = fix_batch(batch, batch_num, total_batches, model)
        batch_time = time.time() - batch_start

        for orig, new in zip(batch, fixed):
            if orig != new:
                stats.batched_success += 1
            else:
                stats.unchanged += 1

        fixed_paragraphs.extend(fixed)
        print(f"    Done in {batch_time:.1f}s ({batch_time/len(batch):.2f}s/para)")

    stats.total_time = time.time() - start_time
    text = "\n\n".join(fixed_paragraphs)

    if text == original:
        print("\nNo changes made.")
        return stats

    orig_words = len(original.split())
    new_words = len(text.split())
    print(f"\nWord count: {orig_words} -> {new_words} ({new_words - orig_words:+d})")

    if dry_run:
        print("[DRY RUN - no changes saved]")
    else:
        backup_path = filepath.with_suffix(".md.pre-llm-backup")
        if not backup_path.exists():
            with open(backup_path, "w", encoding="utf-8") as f:
                f.write(original)
            print(f"Backup: {backup_path.name}")

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"Saved: {filepath.name}")

    return stats


def main():
    parser = argparse.ArgumentParser(
        description="Fast LLM-assisted OCR cleanup using Ollama. Batches paragraphs for speed."
    )
    parser.add_argument("input", help="Markdown file or directory")
    parser.add_argument(
        "--batch-size",
        "-b",
        type=int,
        default=5,
        help="Paragraphs per batch (default: 5)",
    )
    parser.add_argument("--dry-run", "-n", action="store_true", help="Preview without saving")
    parser.add_argument(
        "--model",
        "-m",
        default=DEFAULT_MODEL,
        help=f"Ollama model to use (default: {DEFAULT_MODEL})",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("FAST LLM OCR CLEANUP (Safe Batching)")
    print("=" * 60)

    # Check Ollama
    try:
        r = requests.get("http://localhost:11434/api/tags", timeout=5)
        if r.status_code != 200:
            print("ERROR: Ollama not responding")
            return
        models = [m["name"] for m in r.json().get("models", [])]
        if args.model not in models and f"{args.model}:latest" not in models:
            print(f"ERROR: Model {args.model} not found. Available: {models}")
            return
        print(f"Ollama ready with {args.model}")
    except Exception as e:
        print(f"ERROR: Cannot connect to Ollama: {e}")
        return

    input_path = Path(args.input)
    if input_path.is_file():
        files = [input_path]
    elif input_path.is_dir():
        files = [
            f
            for f in input_path.rglob("*.md")
            if not f.name.startswith("_")
            and ".bak" not in f.name
            and "backup" not in f.name.lower()
        ]
    else:
        print(f"Error: {input_path} is not a valid file or directory")
        sys.exit(1)

    if not files:
        print("No files found to process")
        return

    print(f"Files to process: {len(files)}")
    if args.dry_run:
        print("[DRY RUN MODE]")
    print()

    total_stats = Stats()
    for f in files:
        stats = process_file(f, batch_size=args.batch_size, dry_run=args.dry_run, model=args.model)
        total_stats.total_paragraphs += stats.total_paragraphs
        total_stats.batched_success += stats.batched_success
        total_stats.single_fallback += stats.single_fallback
        total_stats.unchanged += stats.unchanged
        total_stats.failed += stats.failed
        total_stats.total_time += stats.total_time

    print("\n" + "=" * 60)
    print(total_stats.summary())
    print("=" * 60)


if __name__ == "__main__":
    main()
