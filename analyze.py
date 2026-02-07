#!/usr/bin/env python3
"""
Analyze PDFs to determine which have extractable text vs scanned images.

Usage:
    python analyze.py <directory_or_file>
    python analyze.py ./my-pdfs/
    python analyze.py document.pdf
"""

import argparse
import pdfplumber
from pathlib import Path


def analyze_pdf(pdf_path):
    """Check how much text is extractable from a PDF."""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            total_pages = len(pdf.pages)
            total_chars = 0
            sample_text = ""

            for i, page in enumerate(pdf.pages[:5]):
                text = page.extract_text() or ""
                total_chars += len(text)
                if i == 0 and text:
                    sample_text = text[:500]

            avg_chars_per_page = total_chars / min(5, total_pages)

            return {
                "pages": total_pages,
                "avg_chars": avg_chars_per_page,
                "has_text": avg_chars_per_page > 500,
                "sample": sample_text,
            }
    except Exception as e:
        return {"error": str(e)}


def main():
    parser = argparse.ArgumentParser(
        description="Analyze PDFs to determine if they contain extractable text or scanned images."
    )
    parser.add_argument(
        "path",
        help="Path to a PDF file or directory containing PDFs",
    )
    parser.add_argument(
        "--threshold",
        type=int,
        default=500,
        help="Minimum avg chars/page to consider text-based (default: 500)",
    )
    args = parser.parse_args()

    path = Path(args.path)
    if path.is_file():
        pdf_files = [path]
    elif path.is_dir():
        pdf_files = list(path.rglob("*.pdf"))
    else:
        print(f"Error: {path} is not a valid file or directory")
        return

    print("=" * 70)
    print("PDF ANALYSIS - Text vs Scanned Images")
    print("=" * 70)

    text_pdfs = []
    scan_pdfs = []

    for pdf_file in pdf_files:
        print(f"\n{pdf_file.name}")
        print("-" * 50)

        result = analyze_pdf(pdf_file)

        if "error" in result:
            print(f"  ERROR: {result['error']}")
            continue

        print(f"  Pages: {result['pages']}")
        print(f"  Avg chars/page: {result['avg_chars']:.0f}")

        if result["has_text"]:
            print("  Status: TEXT-BASED (can extract directly)")
            text_pdfs.append(pdf_file)
            if result["sample"]:
                preview = result["sample"][:200].replace("\n", " ")
                print(f"  Preview: {preview}...")
        else:
            print("  Status: SCANNED IMAGE (needs OCR)")
            scan_pdfs.append(pdf_file)

    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)

    print(f"\nText-based PDFs (can convert directly): {len(text_pdfs)}")
    for f in text_pdfs:
        print(f"  - {f.name}")

    print(f"\nScanned PDFs (need OCR): {len(scan_pdfs)}")
    for f in scan_pdfs:
        print(f"  - {f.name}")


if __name__ == "__main__":
    main()
