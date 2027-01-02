#!/usr/bin/env python3
"""Build the user guides as PDF files (DE, EN, NL, ZH): a tool for releases, not part of the integration.

Needs on the build machine: ``pandoc`` (Markdown → HTML) and for HTML → PDF either Chromium
through the Python package ``playwright`` (page numbers in the footer) or ``wkhtmltopdf``
(fallback, without page numbers); for Chinese a font with CJK glyphs (e.g. Noto Sans CJK).
The integration itself uses none of them.

    python3 tools/build_pdf.py            # all languages → build/pdf/
    python3 tools/build_pdf.py de en      # only these

The PDFs are meant to be attached to a release; they are not committed.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs" / "guide"
OUT = ROOT / "build" / "pdf"
LANGS = {"de": "Benutzerhandbuch", "en": "User guide", "nl": "Gebruikershandleiding", "zh-Hans": "用户手册"}
PAGE = {"de": "Seite", "en": "Page", "nl": "Pagina", "zh-Hans": "第"}
PAGE_END = {"zh-Hans": " 页"}

CSS = """
@page { size: A4; }
html { font-family: "Noto Sans", "Noto Sans CJK SC", "DejaVu Sans", sans-serif; font-size: 10.5pt; line-height: 1.45; color: #1d1d1f; }
body { margin: 0; }
h1 { font-size: 22pt; margin: 0 0 6pt; color: #0b5c8c; }
h2 { font-size: 15pt; margin: 18pt 0 6pt; padding-top: 6pt; border-top: 0.6pt solid #c7c7cc; color: #0b5c8c; page-break-after: avoid; }
h3 { font-size: 12pt; margin: 12pt 0 4pt; page-break-after: avoid; }
h4 { font-size: 10.5pt; margin: 10pt 0 3pt; page-break-after: avoid; }
p, li { orphans: 3; widows: 3; }
a { color: #0b5c8c; text-decoration: none; }
code { font-family: "DejaVu Sans Mono", monospace; font-size: 9pt; background: #f2f2f7; padding: 0 2pt; border-radius: 2pt; }
pre { background: #f2f2f7; padding: 6pt; border-radius: 4pt; font-size: 8.5pt; white-space: pre-wrap; page-break-inside: avoid; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: #eef3f8; text-align: left; font-weight: 600; }
th, td { border: 0.5pt solid #c7c7cc; padding: 3pt 4pt; vertical-align: top; }
img { max-width: 100%; page-break-inside: avoid; }
hr { border: 0; border-top: 0.6pt solid #c7c7cc; margin: 12pt 0; }
blockquote { margin: 6pt 0; padding: 4pt 8pt; border-left: 3pt solid #0b5c8c; background: #f5f9fc; }
"""


def need(prog: str) -> str:
    path = shutil.which(prog)
    if not path:
        sys.exit(f"build_pdf: {prog} is missing on this machine")
    return path


def version() -> str:
    text = (ROOT / "custom_components" / "ampere_modbus" / "manifest.json").read_text(encoding="utf-8")
    m = re.search(r'"version"\s*:\s*"([^"]+)"', text)
    return m.group(1) if m else ""


def build(lang: str, pandoc: str, wk: str) -> Path:
    src = GUIDE / f"user-guide.{lang}.md"
    md = src.read_text(encoding="utf-8")
    # Rows of the generated list of log variables get an anchor (links elsewhere point to #v-name).
    md = re.sub(r"(<!-- log-variables:begin.*?-->)(.*?)(<!-- log-variables:end -->)",
                lambda m: m.group(1) + re.sub(r"^\| `([a-z0-9_]+)`", r'| <span id="v-\1"></span>`\1`', m.group(2), flags=re.M)
                + m.group(3), md, flags=re.S)
    # Internal HTML comments (markers for generated tables) are not content.
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    # The language links at the top point to the other Markdown files: not useful in a PDF.
    md = re.sub(r"^[^\n]*\]\(user-guide\.[A-Za-z-]+\.md\)[^\n]*\n", "", md, count=1, flags=re.M)
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "guide.css").write_text(CSS, encoding="utf-8")
        (tmp / "guide.md").write_text(md, encoding="utf-8")
        html = tmp / "guide.html"
        subprocess.run([pandoc, "-f", "gfm", "-t", "html5", "-s", "--css", "guide.css",
                        "--metadata", f"pagetitle={LANGS[lang]}", "--metadata", f"lang={lang}",
                        "--resource-path", str(GUIDE), "-o", str(html), str(tmp / "guide.md")],
                       check=True, cwd=tmp)
        # Images are written relative to docs/guide; make them absolute for the renderer.
        page = html.read_text(encoding="utf-8")
        page = re.sub(r'src="(\.\./images/[^"]+)"', lambda m: f'src="{(GUIDE / m.group(1)).resolve().as_uri()}"', page)
        html.write_text(page, encoding="utf-8")
        out = OUT / f"user-guide.{lang}.pdf"
        ver = version()
        if chromium_pdf(html, out, lang, ver):
            return out
        subprocess.run([wk, "--quiet", "--enable-local-file-access", "--encoding", "utf-8",
                        "--page-size", "A4", "--margin-top", "18mm", "--margin-bottom", "16mm",
                        "--margin-left", "16mm", "--margin-right", "16mm",
                        "--title", f"SAJ H2 Storage HEMS – {LANGS[lang]} {ver}",
                        str(html), str(out)], check=True, cwd=tmp)
    return out


def chromium_pdf(html: Path, out: Path, lang: str, ver: str) -> bool:
    """HTML → PDF with Chromium (playwright); False if it is not installed."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    small = 'style="font-size:7.5pt;color:#6e6e73;width:100%;margin:0 16mm;display:flex;justify-content:space-between"'
    head = f'<div {small}><span>SAJ H2 Storage HEMS · {LANGS[lang]}</span><span>{ver}</span></div>'
    foot = (f'<div {small}><span></span><span>{PAGE[lang]} <span class="pageNumber"></span> / '
            f'<span class="totalPages"></span>{PAGE_END.get(lang, "")}</span></div>')
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        page.goto(html.as_uri(), wait_until="networkidle")
        page.pdf(path=str(out), format="A4", print_background=True, display_header_footer=True,
                 header_template=head, footer_template=foot,
                 margin={"top": "18mm", "bottom": "16mm", "left": "16mm", "right": "16mm"})
        browser.close()
    return True


def main(argv: list[str]) -> None:
    pandoc, wk = need("pandoc"), shutil.which("wkhtmltopdf") or ""
    langs = argv or list(LANGS)
    for lang in langs:
        if lang not in LANGS:
            sys.exit(f"build_pdf: unknown language {lang} (known: {', '.join(LANGS)})")
        print(f"written: {build(lang, pandoc, wk).relative_to(ROOT)}")


if __name__ == "__main__":
    main(sys.argv[1:])
