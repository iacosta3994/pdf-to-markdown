#!/usr/bin/env python3
"""
Convert ePub files to Markdown.

Usage:
    python convert_epub.py book.epub
    python convert_epub.py book.epub -o output.md
    python convert_epub.py ./ebooks/ -o ./markdown/
"""

import argparse
import re
import sys
from pathlib import Path

import ebooklib
from bs4 import BeautifulSoup
from ebooklib import epub


def html_to_markdown(html_content):
    """Convert HTML to simple Markdown."""
    soup = BeautifulSoup(html_content, "html.parser")

    for tag in soup(["script", "style"]):
        tag.decompose()

    for i in range(1, 7):
        for tag in soup.find_all(f"h{i}"):
            tag.string = f"\n{'#' * i} {tag.get_text().strip()}\n"

    for tag in soup.find_all("p"):
        text = tag.get_text().strip()
        if text:
            tag.string = f"\n{text}\n"

    for tag in soup.find_all(["em", "i"]):
        tag.string = f"*{tag.get_text()}*"

    for tag in soup.find_all(["strong", "b"]):
        tag.string = f"**{tag.get_text()}**"

    for tag in soup.find_all("blockquote"):
        lines = tag.get_text().strip().split("\n")
        quoted = "\n".join([f"> {line}" for line in lines])
        tag.string = f"\n{quoted}\n"

    text = soup.get_text()
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r" +", " ", text)

    return text.strip()


def convert_epub_to_markdown(epub_path, output_path):
    """Convert an ePub file to Markdown."""
    print(f"Converting: {epub_path}")

    try:
        book = epub.read_epub(str(epub_path))

        title = book.get_metadata("DC", "title")
        title = title[0][0] if title else Path(epub_path).stem

        creator = book.get_metadata("DC", "creator")
        author = creator[0][0] if creator else "Unknown"

        md_content = f"# {title}\n\n"
        md_content += f"**Author:** {author}\n\n"
        md_content += "---\n\n"

        for item in book.get_items():
            if item.get_type() == ebooklib.ITEM_DOCUMENT:
                content = item.get_content().decode("utf-8", errors="ignore")
                md_content += html_to_markdown(content)
                md_content += "\n\n---\n\n"

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(md_content)

        print(f"  -> Saved to: {output_path}")
        return True

    except Exception as e:
        print(f"  -> Error: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Convert ePub files to Markdown."
    )
    parser.add_argument(
        "input",
        help="ePub file or directory containing ePub files",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Output file or directory (default: same location with .md extension)",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if input_path.is_file():
        epub_files = [input_path]
    elif input_path.is_dir():
        epub_files = list(input_path.rglob("*.epub"))
    else:
        print(f"Error: {input_path} is not a valid file or directory")
        sys.exit(1)

    print(f"\nFound {len(epub_files)} ePub files to convert:\n")

    success = 0
    for epub_file in epub_files:
        if args.output:
            out = Path(args.output)
            if out.is_dir() or (len(epub_files) > 1 and not out.suffix):
                out.mkdir(parents=True, exist_ok=True)
                output_path = out / (epub_file.stem + ".md")
            else:
                output_path = out
        else:
            output_path = epub_file.with_suffix(".md")

        if convert_epub_to_markdown(epub_file, output_path):
            success += 1

    print(f"\nConverted {success}/{len(epub_files)} files")


if __name__ == "__main__":
    main()
