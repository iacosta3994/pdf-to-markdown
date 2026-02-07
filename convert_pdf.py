#!/usr/bin/env python3
"""
Convert PDF files to Markdown.
- Directly extracts text from text-based PDFs
- Uses OCR (EasyOCR) for scanned image PDFs

Usage:
    python convert_pdf.py document.pdf
    python convert_pdf.py document.pdf -o output.md
    python convert_pdf.py ./pdfs/ -o ./markdown/
    python convert_pdf.py document.pdf --force-ocr
"""

import argparse
import io
import os
import re
import sys
from datetime import datetime
from pathlib import Path

import fitz  # PyMuPDF
import pdfplumber

# Fix Windows console encoding
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(
        sys.stdout.buffer, encoding="utf-8", errors="replace"
    )
    sys.stderr = io.TextIOWrapper(
        sys.stderr.buffer, encoding="utf-8", errors="replace"
    )

# Lazy-loaded OCR reader
_reader = None


def get_ocr_reader():
    """Lazy-load the EasyOCR reader."""
    global _reader
    if _reader is None:
        import easyocr
        import torch

        use_gpu = torch.cuda.is_available()
        gpu_name = torch.cuda.get_device_name(0) if use_gpu else "N/A"
        print(
            f"  Initializing OCR engine (GPU: {gpu_name if use_gpu else 'None - using CPU'})..."
        )
        _reader = easyocr.Reader(["en"], gpu=use_gpu, verbose=False)
    return _reader


def has_extractable_text(pdf_path, threshold=500):
    """Check if PDF has enough extractable text."""
    try:
        with pdfplumber.open(pdf_path) as pdf:
            chars = 0
            for page in pdf.pages[:5]:
                text = page.extract_text() or ""
                chars += len(text)
            avg = chars / min(5, len(pdf.pages))
            return avg > threshold
    except Exception:
        return False


def extract_text_directly(pdf_path):
    """Extract text from a text-based PDF."""
    print("  Using direct text extraction...")
    text_content = []

    with pdfplumber.open(pdf_path) as pdf:
        total = len(pdf.pages)
        for i, page in enumerate(pdf.pages):
            if (i + 1) % 20 == 0:
                print(f"    Page {i+1}/{total}")
            text = page.extract_text() or ""
            if text.strip():
                text_content.append(text)

    return "\n\n".join(text_content)


def ocr_pdf(pdf_path):
    """OCR a scanned PDF using EasyOCR."""
    print("  Using OCR for scanned pages...")
    ocr = get_ocr_reader()
    text_content = []

    doc = fitz.open(pdf_path)
    total = len(doc)

    for i in range(total):
        if (i + 1) % 5 == 0 or i == 0:
            print(f"    OCR page {i+1}/{total}...")

        page = doc[i]

        # Render page to image (2x zoom for ~150 DPI)
        mat = fitz.Matrix(2.0, 2.0)
        pix = page.get_pixmap(matrix=mat)

        # Save temporarily
        img_path = f"_temp_page_{i}.png"
        pix.save(img_path)

        try:
            results = ocr.readtext(img_path, detail=0, paragraph=True)
            page_text = "\n".join(results)
            if page_text.strip():
                text_content.append(page_text)
        except Exception as e:
            print(f"    Warning: OCR failed on page {i+1}: {e}")

        try:
            os.remove(img_path)
        except OSError:
            pass

    doc.close()
    return "\n\n".join(text_content)


def clean_text(text):
    """Clean up extracted/OCR'd text."""
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"(\n\s*){3,}", "\n\n", text)
    text = re.sub(r"- \n", "", text)
    text = re.sub(r"([a-z])\n([a-z])", r"\1 \2", text)
    text = re.sub(r"\.(\s+)([A-Z])", r".\n\n\2", text)
    return text.strip()


def text_to_markdown(title, author, text, method):
    """Format extracted text as Markdown."""
    return f"""# {title}

**Author:** {author}
**Converted:** {datetime.now().strftime('%Y-%m-%d')}
**Method:** {method}

---

{text}

---

*Converted from PDF using [pdf-to-markdown](https://github.com). May contain errors if OCR was used.*
"""


def convert_pdf_to_markdown(pdf_path, output_path, force_ocr=False):
    """Convert a PDF file to Markdown."""
    pdf_path = Path(pdf_path)
    print(f"\nConverting: {pdf_path.name}")
    print("-" * 50)

    # Extract title/author from filename
    name = pdf_path.stem
    match = re.match(r"(.+?)\s*\((\d{4})\)\s*-\s*(.+)", name)
    if match:
        title = f"{match.group(1)} ({match.group(2)})"
        author = match.group(3)
    else:
        title = name
        author = "Unknown"

    # Determine extraction method
    if not force_ocr and has_extractable_text(pdf_path):
        text = extract_text_directly(pdf_path)
        method = "direct text extraction"
    else:
        text = ocr_pdf(pdf_path)
        method = "OCR (EasyOCR)"

    text = clean_text(text)
    markdown = text_to_markdown(title, author, text, method)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(markdown)

    print(f"  Method: {method}")
    print(f"  Output: {output_path}")
    print(f"  Characters: {len(text):,}")

    return True


def main():
    parser = argparse.ArgumentParser(
        description="Convert PDF files to Markdown. Automatically detects text-based vs scanned PDFs."
    )
    parser.add_argument(
        "input",
        help="PDF file or directory containing PDFs",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output file or directory (default: same location as input with .md extension)",
    )
    parser.add_argument(
        "--force-ocr",
        action="store_true",
        help="Force OCR even for text-based PDFs",
    )
    parser.add_argument(
        "--skip-existing",
        action="store_true",
        help="Skip conversion if .md file already exists",
    )
    args = parser.parse_args()

    input_path = Path(args.input)

    if input_path.is_file():
        pdf_files = [input_path]
    elif input_path.is_dir():
        pdf_files = list(input_path.rglob("*.pdf"))
    else:
        print(f"Error: {input_path} is not a valid file or directory")
        sys.exit(1)

    print("=" * 60)
    print("PDF TO MARKDOWN CONVERTER")
    print("=" * 60)
    print(f"\nFound {len(pdf_files)} PDF files")

    success = 0
    for pdf_file in pdf_files:
        # Determine output path
        if args.output:
            out = Path(args.output)
            if out.is_dir() or (len(pdf_files) > 1 and not out.suffix):
                out.mkdir(parents=True, exist_ok=True)
                md_path = out / (pdf_file.stem + ".md")
            else:
                md_path = out
        else:
            md_path = pdf_file.with_suffix(".md")

        if args.skip_existing and md_path.exists():
            print(f"\nSkipping {pdf_file.name} (markdown exists)")
            continue

        try:
            if convert_pdf_to_markdown(pdf_file, md_path, force_ocr=args.force_ocr):
                success += 1
        except Exception as e:
            print(f"\nERROR with {pdf_file.name}: {e}")

    print("\n" + "=" * 60)
    print(f"Converted {success}/{len(pdf_files)} files")
    print("=" * 60)


if __name__ == "__main__":
    main()
