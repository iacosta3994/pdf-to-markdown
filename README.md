# pdf-to-markdown

A toolkit for converting PDFs and ePubs to clean Markdown files. Handles both text-based and scanned (image) PDFs using OCR, with a multi-stage cleanup pipeline to fix common OCR artifacts.

## What's Included

| Tool | Purpose |
|------|---------|
| `analyze.py` | Determine if PDFs are text-based or scanned images |
| `convert_pdf.py` | Convert PDFs to Markdown (auto-detects text vs scanned) |
| `convert_epub.py` | Convert ePub files to Markdown |
| `cleanup_ocr.py` | Fix common OCR character errors and hyphenation |
| `cleanup_enhanced.py` | Advanced cleanup: headers, lists, paragraphs, punctuation |
| `grammar_check.py` | Grammar-aware corrections via LanguageTool |
| `llm_cleanup.py` | LLM-assisted cleanup via Ollama (local, private) |

## Pipeline

```
PDF/ePub ──> convert_pdf.py / convert_epub.py ──> Raw Markdown
                                                       │
                                        cleanup_ocr.py │ (regex fixes)
                                                       │
                                   cleanup_enhanced.py │ (structure)
                                                       │
                                     grammar_check.py  │ (grammar)
                                                       │
                                       llm_cleanup.py  │ (AI polish)
                                                       ▼
                                                 Clean Markdown
```

Each stage is independent - use whichever steps you need.

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Analyze a directory of PDFs
python analyze.py ./my-pdfs/

# Convert a single PDF
python convert_pdf.py document.pdf

# Convert all PDFs in a directory
python convert_pdf.py ./my-pdfs/ -o ./output/

# Convert an ePub
python convert_epub.py book.epub

# Clean up OCR artifacts
python cleanup_ocr.py output.md

# Full enhanced cleanup
python cleanup_enhanced.py output.md --full
```

## Tool Details

### analyze.py - PDF Analyzer

Checks whether PDFs contain extractable text or are scanned images (requiring OCR).

```bash
python analyze.py document.pdf
python analyze.py ./pdfs/              # Analyze all PDFs in directory
python analyze.py ./pdfs/ --threshold 300  # Custom text threshold
```

### convert_pdf.py - PDF to Markdown

Automatically detects text-based vs scanned PDFs. Uses direct text extraction for text PDFs and EasyOCR (with GPU acceleration) for scanned documents.

```bash
python convert_pdf.py document.pdf                    # Output: document.md
python convert_pdf.py document.pdf -o clean.md        # Custom output name
python convert_pdf.py ./pdfs/ -o ./markdown/           # Batch convert
python convert_pdf.py document.pdf --force-ocr         # Force OCR even for text PDFs
python convert_pdf.py ./pdfs/ --skip-existing          # Don't re-convert
```

### convert_epub.py - ePub to Markdown

Extracts text from ePub files, converting HTML chapters to Markdown with headings, emphasis, and blockquotes preserved.

```bash
python convert_epub.py book.epub
python convert_epub.py ./ebooks/ -o ./markdown/
```

### cleanup_ocr.py - Basic OCR Cleanup

Fixes the most common OCR errors using regex patterns:
- Character substitutions (`thc` → `the`, `Ielation` → `relation`)
- Hyphenated line breaks (`informa-\ntion` → `information`)
- Split words (`pub lic` → `public`)
- Optional spell checking

```bash
python cleanup_ocr.py document.md                # Fix and backup original
python cleanup_ocr.py document.md --dry-run      # Preview changes
python cleanup_ocr.py ./markdown/ --spellcheck   # With spell checking
```

### cleanup_enhanced.py - Enhanced Cleanup

Everything in basic cleanup plus structural improvements:
- Page header/number removal
- Section header detection and Markdown formatting
- List detection and formatting
- Paragraph break improvement
- Optional LLM-assisted cleanup via Ollama

```bash
python cleanup_enhanced.py document.md              # Full cleanup
python cleanup_enhanced.py document.md --quick      # Characters + hyphenation only
python cleanup_enhanced.py document.md --full       # All features + LLM
python cleanup_enhanced.py document.md --llm --llm-model mistral
```

### grammar_check.py - Grammar Checking

Uses [LanguageTool](https://languagetool.org/) for context-sensitive corrections (subject-verb agreement, a/an, comma placement, etc.).

```bash
# Using local LanguageTool server (faster, recommended)
pip install language-tool-python
python grammar_check.py document.md

# Using public API (no install, rate-limited)
python grammar_check.py document.md --api

python grammar_check.py document.md --dry-run
```

### llm_cleanup.py - LLM Cleanup

Uses a local Ollama model to fix OCR errors that regex patterns miss. Batches paragraphs for speed and validates output to prevent text loss.

**Requires [Ollama](https://ollama.com/) running locally.**

```bash
python llm_cleanup.py document.md                     # Default model
python llm_cleanup.py document.md --model mistral      # Different model
python llm_cleanup.py document.md --batch-size 3       # Smaller batches
python llm_cleanup.py ./markdown/ --dry-run            # Preview
```

## Requirements

**Core (PDF conversion):**
- Python 3.9+
- pdfplumber, PyMuPDF, EasyOCR, PyTorch

**Core (ePub conversion):**
- ebooklib, BeautifulSoup4

**Optional (cleanup):**
- pyspellchecker - for spell checking in `cleanup_ocr.py`
- language-tool-python - for grammar checking
- [Ollama](https://ollama.com/) - for LLM-assisted cleanup

**GPU acceleration:** EasyOCR supports CUDA GPUs for faster OCR. Install the appropriate PyTorch version for your GPU.

## Tips

- **Start with `analyze.py`** to understand what you're working with before converting
- **Text-based PDFs** convert fast and clean; scanned PDFs need OCR and more cleanup
- **Run cleanup stages incrementally** - check results after each stage
- **Use `--dry-run`** on cleanup tools to preview changes before committing
- **Backup files are created automatically** (`.bak` extension) before any modifications
- The OCR character fix patterns are tuned for English-language documents but can be extended

## License

MIT
