#!/usr/bin/env python3
"""Validate content, links, page budget and PDF previews; write explicit QA results."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit
from document_checks import check_docx, docx_text, missing_content, source_inventory

NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
PRINT_WIDTH_PX = 680


def parse_qa(md_path: Path, docx_path: Path, cover: bool = False) -> list[str]:
    content, links = check_docx(md_path, docx_path, cover)
    return content + links


def result(problems: list[str]) -> dict:
    return {"status": "fail" if problems else "pass", "details": problems}


def same_url(url: str) -> str:
    """Equivalence Chrome applies when printing: lowercase scheme/host, empty web path -> "/".

    Paths, queries, and fragments are compared exactly; a different destination still fails.
    """
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https"):
        return url
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path or "/", parts.query, parts.fragment))


def pdf_checks(source: Path, pdf_path: Path, max_pages: int, cover: bool = False) -> dict:
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Missing PDF: {pdf_path}")
    try:
        from pypdf import PdfReader
    except ImportError:
        return {key: {"status": "skipped", "details": ["Install pypdf for PDF validation"]}
                for key in ("pdf_content", "pdf_links", "pages")}
    reader = PdfReader(str(pdf_path), strict=True)
    fragments, expected_links = source_inventory(source, cover)
    texts = [page.extract_text() or "" for page in reader.pages]
    urls = set()
    for page in reader.pages:
        for ref in page.get("/Annots", []):
            action = ref.get_object().get("/A")
            if action:
                url = action.get_object().get("/URI")
                if url:
                    urls.add(same_url(str(url)))
    pages = len(reader.pages)
    return {
        "pdf_content": result(missing_content(fragments, "\n".join(texts), ignore_spaces=True)),
        "pdf_links": result([f"missing PDF destination: {url}" for url in sorted({url for _, url in expected_links if same_url(url) not in urls})]),
        "pages": {**result([] if 0 < pages <= max_pages else [f"{pages} pages violates policy (1–{max_pages})"]), "count": pages, "limit": max_pages},
    }


MAX_CONTACTS = 3
MAX_HEADLINE = 60


def header_problems(source: Path) -> list[str]:
    """The header is the name, the target role title, and at most three contacts."""
    model = kit.load_module("resume_model", "resume_model.py")
    data = model.parse(source.read_text(encoding="utf-8"))
    problems = []
    headline = data["headline"]
    if "|" in headline or len(headline) > MAX_HEADLINE:
        problems.append(f"headline should be the target role title, not a keyword list: {headline!r}")
    contact_lines = kit.load_profile()["contact_lines"]
    count = (len(kit.contact_items()) if contact_lines
             else sum(len([p for p in raw.split("|") if p.strip()]) for raw in data["contacts"]))
    if count > MAX_CONTACTS:
        problems.append(f"{count} header contacts; keep at most {MAX_CONTACTS} (for example LinkedIn, website, email)")
    return problems


def soft_color() -> tuple[int, int, int]:
    """The muted text color the PDF uses for company descriptions (--soft in md_to_pdf)."""
    css = kit.load_module("md_to_pdf", "md_to_pdf.py").CSS
    value = re.search(r"--soft:\s*#([0-9a-fA-F]{6})", css).group(1)
    return tuple(int(value[i:i + 2], 16) for i in (0, 2, 4))


def pdf_lines(pdf_path: Path) -> list[list[dict]]:
    """Text lines of each page, top to bottom: start x, text, tallest glyph height, and
    the fill color of the first character."""
    import ctypes
    import pypdfium2
    import pypdfium2.raw as pdfium_c

    pages = []
    with pypdfium2.PdfDocument(str(pdf_path)) as document:
        for index in range(len(document)):
            page = document[index]
            textpage = page.get_textpage()
            chars = []
            for i in range(textpage.count_chars()):
                ch = textpage.get_text_range(i, 1)
                if not ch.strip():
                    continue
                left, bottom, right, top = textpage.get_charbox(i, loose=True)
                rgba = [ctypes.c_uint() for _ in range(4)]
                pdfium_c.FPDFText_GetFillColor(textpage.raw, i, *(ctypes.byref(c) for c in rgba))
                color = tuple(c.value for c in rgba[:3])
                chars.append((ch, left, right, (top + bottom) / 2, top - bottom, color))
            textpage.close()
            page.close()
            rows: list[list[tuple]] = []
            for char in sorted(chars, key=lambda c: (-c[3], c[1])):
                if rows and abs(rows[-1][0][3] - char[3]) < 2.5:
                    rows[-1].append(char)
                else:
                    rows.append([char])
            lines = []
            for row in rows:
                row.sort(key=lambda c: c[1])
                text, prev = "", None
                for ch, left, right, _, height, _color in row:
                    if prev is not None and left - prev > height * 0.15:
                        text += " "
                    text += ch
                    prev = right
                lines.append({"x": row[0][1], "text": text, "height": max(c[4] for c in row), "color": row[0][5]})
            pages.append(lines)
    return pages


def wrapped_lines(pdf_path: Path) -> list[str]:
    """Experience bullets, company descriptions and skill rows that run onto a second line.

    Section headings are the lines set larger than body text. In Experience, a bullet
    line starts with the bullet glyph and a wrapped line starts at the text indent
    without one. A company description is set in the muted color at the left margin, so
    two such lines in a row mean it wrapped. In Skills, each row starts at the left margin with its label; a wrapped
    row continues in the value column with nothing at the margin.
    """
    pages = pdf_lines(pdf_path)
    heights = sorted(line["height"] for lines in pages for line in lines)
    if not heights:
        return []
    body = heights[len(heights) // 2]
    problems: list[str] = []
    section, last, about = "", "", ""
    soft = soft_color()

    def muted(line: dict) -> bool:
        return sum(abs(a - b) for a, b in zip(line["color"], soft)) < 30

    for lines in pages:
        margin = min(line["x"] for line in lines) if lines else 0
        for line in lines:
            text = line["text"]
            if line["height"] > body * 1.25:
                section = text.strip().lower()
                continue
            if section in ("experience", "work experience"):
                if text.startswith("•"):
                    last, about = text[1:].strip(), ""
                    continue
                # Bullet text is indented about 10pt past the glyph at the margin.
                if last and margin + 4 < line["x"] < margin + 20:
                    problems.append(f"experience bullet wraps to a second line: {last[:70]!r}")
                    last = ""
                elif line["x"] <= margin + 1:
                    last = ""
                    if muted(line) and about:
                        problems.append(f"company description wraps to a second line: {about[:70]!r}")
                    about = text if muted(line) and not about else ""
            elif section == "skills":
                if line["x"] <= margin + 1:
                    last = text
                elif last and line["x"] > margin + 40:
                    problems.append(f"skills row wraps to a second line: {last[:70]!r}")
                    last = ""
    return problems


def layout_checks(source: Path, pdf_path: Path) -> dict:
    """One-glance layout: short header, one-line bullets, company descriptions and skill rows."""
    problems = header_problems(source)
    try:
        import pypdfium2  # noqa: F401
    except ImportError:
        if problems:
            return result(problems)
        return {"status": "skipped", "details": ["Install pypdfium2 to check that bullets, company descriptions and skill rows fit on one line"]}
    return result(problems + wrapped_lines(pdf_path))


def wrap_screenshot(html_path: Path, out: Path, height: int) -> None:
    """Optional HTML preview, not evidence of PDF pagination."""
    kit.run_chrome("--hide-scrollbars", f"--screenshot={out.resolve()}",
                   f"--window-size={PRINT_WIDTH_PX},{height}", html_path.resolve().as_uri(), output=out)


def render_pdf(pdf_path: Path) -> list[Path]:
    digest = hashlib.sha256(pdf_path.read_bytes()).hexdigest()[:12]
    directory = pdf_path.parent / f"{pdf_path.stem}-pages-{digest}"
    renderer = shutil.which("pdftoppm")
    if renderer:
        directory.mkdir(exist_ok=True)
        subprocess.run([renderer, "-scale-to", "1600", "-png", str(pdf_path.resolve()), str(directory / "page")],
                       check=True, capture_output=True, timeout=60)
    else:
        try:
            import pypdfium2
        except ImportError:
            return []
        directory.mkdir(exist_ok=True)
        with pypdfium2.PdfDocument(str(pdf_path)) as document:
            for index in range(len(document)):
                page = document[index]
                bitmap = page.render(scale=1.5)
                try:
                    bitmap.to_pil().save(directory / f"page-{index + 1}.png")
                finally:
                    bitmap.close()
                    page.close()
    return sorted(directory.glob("page-*.png"), key=lambda p: int(re.search(r"(\d+)\.png$", p.name).group(1)))


def run(source: Path, max_pages: int = 2, cover: bool = False, render: bool = True,
        visual_review: str | None = None) -> dict:
    checks = {}
    try:
        content, links = check_docx(source, source.with_suffix(".docx"), cover)
        checks.update(docx_content=result(content), docx_links=result(links))
    except Exception as exc:
        # Malformed ZIP/XML/PDF inputs must produce a report, not a silent pass.
        checks["docx_content"] = result([str(exc)])
    pdf = source.with_suffix(".pdf")
    try:
        checks.update(pdf_checks(source, pdf, max_pages, cover))
    except Exception as exc:
        checks["pdf_content"] = result([str(exc)])
    if not cover:
        try:
            checks["layout"] = layout_checks(source, pdf)
        except Exception as exc:
            checks["layout"] = result([str(exc)])
    if render and pdf.exists():
        try:
            images = render_pdf(pdf)
            checks["pdf_render"] = {"status": "pass" if images else "skipped", "details":
                [str(p) for p in images] or ["Install pdftoppm or pypdfium2 + Pillow for actual PDF previews"]}
        except Exception as exc:
            checks["pdf_render"] = result([str(exc)])
    else:
        checks["pdf_render"] = {"status": "skipped", "details": ["PDF rendering not requested or file missing"]}
    reviewed = bool(visual_review and visual_review.strip() and pdf.exists())
    checks["visual_review"] = {"status": "pass" if reviewed else "skipped", "details":
        [visual_review] if reviewed else ["Inspect actual PDF pages for clipping, wrapping, and page breaks"]}
    statuses = {value["status"] for value in checks.values()}
    overall = "failed" if "fail" in statuses else "incomplete" if "skipped" in statuses else "passed"
    return {"schema_version": 1, "source": str(source), "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest() if pdf.exists() else None,
            "overall": overall, "checks": checks}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--cover", action="store_true")
    parser.add_argument("--max-pages", type=int, default=kit.load_profile().get("resume_max_pages", 2))
    parser.add_argument("--json", type=Path, help="Report path (default: qa.json next to the source)")
    parser.add_argument("--no-screenshot", action="store_true", help="Skip optional PDF rendering")
    parser.add_argument("--html-preview", action="store_true", help="Also screenshot the HTML version; this does not check PDF page breaks")
    parser.add_argument("--height", type=int, default=1800)
    parser.add_argument("--visual-reviewed", help="Record a review you actually did: who looked at every page and what they saw")
    parser.add_argument("--require-complete", action="store_true", help="Exit 2 when any check is skipped")
    args = parser.parse_args(argv)
    if args.max_pages < 1:
        parser.error("--max-pages must be positive")
    report = run(args.input, args.max_pages, args.cover, not args.no_screenshot, args.visual_reviewed)
    if args.html_preview:
        try:
            wrap_screenshot(args.input.with_suffix(".html"), args.input.with_name(args.input.stem + "-html-preview.png"), args.height)
        except Exception as exc:
            report["checks"]["html_preview"] = result([str(exc)])
            report["overall"] = "failed"
    output = args.json or args.input.with_name("qa.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"QA: {report['overall']} ({output})")
    for key, value in report["checks"].items():
        print(f"  {key}: {value['status']}")
        for detail in value["details"]:
            print(f"    {detail}")
    return 1 if report["overall"] == "failed" else 2 if args.require_complete and report["overall"] != "passed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
