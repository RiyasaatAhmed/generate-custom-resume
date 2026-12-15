#!/usr/bin/env python3
"""Generate linked resume PDF from markdown via HTML + Chrome headless."""
from __future__ import annotations

import argparse
import base64
import html
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit  # noqa: E402

CSS = """
:root { --ink: #232a31; --soft: #5e6a73; --accent: #1f6360; --hair: #d5e0df; --serif: "Charter", "Iowan Old Style", Georgia, serif; }
@page { size: A4; margin: 0.55in 0.65in; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: "Inter", Arial, "Liberation Sans", Helvetica, sans-serif; font-size: 9.25pt; line-height: 1.42; color: var(--ink); -webkit-print-color-adjust: exact; print-color-adjust: exact; }
strong { font-weight: 600; }
a { color: var(--accent); text-decoration: none; }
li, p, .detail { text-wrap: pretty; }
li strong { white-space: nowrap; }
header { display: flex; justify-content: space-between; align-items: flex-end; gap: 18px; padding-bottom: 2px; }
h1 { font-family: var(--serif); font-size: 27pt; font-weight: 700; line-height: 1.12; margin-bottom: 3px; }
.headline { font-size: 11.5pt; font-weight: 500; color: var(--accent); }
.who { flex: 1 1 auto; min-width: 0; }
.reach { flex: 0 0 auto; text-align: right; line-height: 1.6; white-space: nowrap; }
/* Stacked header: a long headline or many links get the full width, with links in one row below. */
header.stacked { display: block; }
header.stacked .reach { text-align: left; white-space: normal; margin-top: 5px; line-height: 1.5; }
.sep { color: var(--hair); margin: 0 7px; }
.meta, .contact { font-size: 8.75pt; color: var(--soft); }
.meta { margin-top: 3px; }
.contact a { color: var(--soft); }
section { margin-top: 15px; }
h2 { display: flex; align-items: center; gap: 10px; font-family: var(--serif); font-size: 12.5pt; font-weight: 700; color: var(--accent); margin-bottom: 7px; break-after: avoid; }
h2::after { content: ""; flex: 1; height: 1px; background: var(--hair); }
section:has(> .skills) { break-inside: avoid; }
.skills div { display: grid; grid-template-columns: 138px 1fr; column-gap: 12px; margin-bottom: 4px; text-wrap: pretty; }
.role { margin-bottom: 13px; break-inside: avoid; }
.role:last-child { margin-bottom: 0; }
.role-header { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; margin-bottom: 1px; }
.role-title { font-weight: 600; font-size: 10pt; }
.role-date { font-size: 8.75pt; white-space: nowrap; color: var(--soft); }
.company { font-size: 9pt; color: var(--soft); display: flex; justify-content: space-between; align-items: baseline; gap: 12px; }
.company-name { font-weight: 600; color: var(--accent); }
.company-links { white-space: nowrap; }
.company-about { font-size: 8.75pt; color: var(--soft); }
ul { list-style: none; margin-top: 4px; }
li { display: flex; align-items: flex-start; margin-bottom: 2px; }
.bullet { flex: 0 0 13px; color: var(--accent); }
.bullet-body { flex: 1; min-width: 0; }
.honor-title { font-weight: 600; }
.detail { color: var(--soft); }
"""

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"


def font_css() -> str:
    """Embed the bundled Inter weights so the PDF does not depend on installed fonts."""
    faces = []
    for weight in (400, 500, 600, 700):
        path = FONT_DIR / f"inter-latin-{weight}-normal.woff2"
        if path.exists():
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            faces.append(
                f"@font-face {{ font-family: 'Inter'; font-weight: {weight}; "
                f"src: url(data:font/woff2;base64,{data}) format('woff2'); }}"
            )
    return "".join(faces)


def company_line_html(company: str, company_name: str, links) -> str:
    url = links.company_website_url(company_name)
    if not company_name or not company.startswith(company_name):
        return html.escape(company)
    name = links.anchor_tag(url, company_name) if url else html.escape(company_name)
    return f"<span class='company-name'>{name}</span>" + html.escape(company[len(company_name) :])


# Contacts sit in a right-hand column beside the name only while both fit; past these
# limits the header stacks so the headline never wraps and the links stay on one row.
SIDE_HEADER_MAX_HEADLINE = 48
SIDE_HEADER_MAX_CONTACTS = 4


def header_contacts(data: dict, links) -> tuple[list[str], bool]:
    """Return the contact rows and whether the header stacks."""
    contact_lines = kit.load_profile()["contact_lines"]
    count = (sum(len(line) for line in contact_lines) if contact_lines
             else sum(len(raw.split("|")) for raw in data["contacts"]))
    stacked = len(data["headline"]) > SIDE_HEADER_MAX_HEADLINE or count > SIDE_HEADER_MAX_CONTACTS
    if contact_lines:
        sep = "<span class='sep'>·</span>" if stacked else "</div><div class='contact'>"
        return [links.contact_line_html(line, sep=sep) for line in contact_lines], stacked
    return [links.inline_to_html(raw) for raw in data["contacts"]], stacked


def render_html(data: dict, links, parse_honor) -> str:
    skills = data["skills"]
    contacts, stacked = header_contacts(data, links)
    meta = f"<div class='meta'>{html.escape(data['relocation'])}</div>" if data["relocation"] else ""
    parts = [
        "<!DOCTYPE html><html lang='en'><head><meta charset='UTF-8' />",
        f"<title>{html.escape(data['name'])} Resume</title>",
        '<base target="_blank" />',
        f"<style>{font_css()}{CSS}</style></head><body><header{' class=stacked' if stacked else ''}>",
        f"<div class='who'><h1>{html.escape(data['name'])}</h1>",
        f"<div class='headline'>{html.escape(data['headline'])}</div>",
        meta,
        "</div><div class='reach'>",
        *(f"<div class='contact'>{c}</div>" for c in contacts),
        "</div></header>",
        (f"<section><h2>Summary</h2><p class='summary'>{links.inline_to_html(data['summary'], skills=skills, kind='summary')}</p></section>" if data["summary"] else ""),
    ]

    def skill_line(line: str) -> str:
        label, sep, rest = line.partition(":")
        if not sep:
            return f"<div>{html.escape(line)}</div>"
        return f"<div><strong>{html.escape(label)}:</strong>{html.escape(rest)}</div>"

    skill_rows = "".join(skill_line(line) for line in data["skills"].splitlines() if line.strip())
    skills_parts = [f"<section><h2>Skills</h2><div class='skills'>{skill_rows}</div></section>"]

    experience_parts = ["<section><h2>Experience</h2>"]
    for role in data["roles"]:
        about = links.company_about_text(role.get("company_name", ""), role.get("about", ""))
        company_html = f"<span>{company_line_html(role['company'], role.get('company_name', ''), links)}</span>"
        link_labels = role.get("links") or []
        if link_labels:
            rendered = []
            for label in link_labels:
                url = links.resolve_link(label, role["company"])
                display = f"[{label}]"
                rendered.append(links.anchor_tag(url, display) if url else html.escape(display))
            company_html += f"<span class='company-links'>{' '.join(rendered)}</span>"
        experience_parts.append(
            f"<div class='role'><div class='role-header'>"
            f"<span class='role-title'>{html.escape(role['title'])}</span>"
            f"<span class='role-date'>{html.escape(role['dates'])}</span></div>"
            f"<div class='company'>{company_html}</div>"
        )
        if about:
            experience_parts.append(f"<div class='company-about'>{html.escape(about)}</div>")
        experience_parts.append("<ul>")
        for bullet in role["bullets"]:
            body = bullet[1:].strip() if bullet.startswith("•") else bullet
            experience_parts.append(
                "<li><span class='bullet'>•</span>"
                f"<span class='bullet-body'>{links.inline_to_html(body, role['company'], skills)}</span></li>"
            )
        experience_parts.append("</ul></div>")
    experience_parts.append("</section>")

    education_parts = []
    if data["education"]:
        education_parts.append("<section><h2>Education</h2>")
        for edu in data["education"]:
            education_parts.append(
                f"<div class='role'><div class='role-header'>"
                f"<span class='role-title'>{html.escape(edu['degree'])}</span>"
                f"<span class='role-date'>{html.escape(edu['dates'])}</span></div>"
            )
            for detail in edu["details"]:
                education_parts.append(f"<div class='detail'>{links.inline_to_html(detail)}</div>")
            education_parts.append("</div>")
        education_parts.append("</section>")

    def extra_section(key: str, title: str) -> list[str]:
        if not data[key]:
            return []
        result = [f"<section><h2>{html.escape(title)}</h2>"]
        for line in data[key]:
            if line.startswith("### "):
                result.append(f"<div class='honor-title'>{links.inline_to_html(line[4:])}</div>")
            elif line.startswith("- "):
                result.append(f"<div>• {links.inline_to_html(line[2:])}</div>")
            else:
                result.append(f"<div>{links.inline_to_html(line)}</div>")
        return result + ["</section>"]

    blocks = {
        "skills": skills_parts if data["skills"] else [],
        "experience": experience_parts if data["roles"] else [],
        "education": education_parts,
        "honors": extra_section("honors", "Honors & Awards"),
        "projects": extra_section("projects", "Projects"),
        "certifications": extra_section("certifications", "Certifications"),
        "publications": extra_section("publications", "Publications"),
    }
    default_order = ["skills", "experience", "education", "honors", "projects", "certifications", "publications"]
    order = [k for k in data.get("order") or default_order if k in blocks]
    for key in default_order:
        if key not in order:
            order.append(key)
    for key in order:
        parts.extend(blocks[key])

    parts.append("</body></html>")
    return "".join(parts)


def print_pdf(html_path: Path, output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    kit.run_chrome(
        "--no-pdf-header-footer", f"--print-to-pdf={output.resolve()}", html_path.resolve().as_uri(), output=output
    )


def convert(md_path: Path, output: Path) -> None:
    md_mod = kit.load_module("md_to_docx", "md_to_docx.py")
    links = kit.load_module("resume_links", "resume_links.py")
    text = md_path.read_text(encoding="utf-8")
    text = re.sub(r"^<!--.*?-->\s*\n?", "", text, flags=re.MULTILINE)
    data = md_mod.parse_md(text)
    output.parent.mkdir(parents=True, exist_ok=True)
    html_path = output.with_suffix(".html")
    html_path.write_text(render_html(data, links, md_mod.parse_honor), encoding="utf-8")
    print_pdf(html_path, output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Convert resume markdown to linked PDF.")
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args(argv)
    output = args.output or args.input.with_suffix(".pdf")
    if not args.input.exists():
        return 1
    convert(args.input, output)
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
