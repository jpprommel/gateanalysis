#!/usr/bin/env python3
"""
Build a single human-readable Word document from the insole build manual.

Combines 00_BUILD_MANUAL.md + 01_QUICK_REFERENCE.md + 02_TROUBLESHOOTING.md into
one .docx with a cover page, contents list, embedded figures, real Word tables,
shaded callout boxes for the "Checkpoint" blocks, and footer page numbers.

Written because pandoc is not available on this machine.

Usage:  python3 make_docx.py
"""
import os
import re

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

try:
    from PIL import Image
    HAVE_PIL = True
except ImportError:
    HAVE_PIL = False

_HERE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(os.path.dirname(_HERE), "docs")
ROOT = os.path.abspath(os.path.join(DOCS, "..", ".."))
OUT = os.path.join(DOCS, "Insole_Build_Manual.docx")

NAVY = RGBColor(0x1C, 0x2B, 0x4A)
ACCENT = RGBColor(0x1F, 0x6F, 0xEB)
WARN = RGBColor(0x8A, 0x2B, 0x06)
MUTED = RGBColor(0x5A, 0x64, 0x72)

MAX_W = 6.4
MAX_H = 7.8


def shade(cell, hexfill):
    pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hexfill)
    pr.append(shd)


def set_cell_borders(cell, left_accent=None, hide=True):
    tcPr = cell._tc.get_or_add_tcPr()
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{edge}")
        if edge == "left" and left_accent:
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "24")
            e.set(qn("w:color"), left_accent)
        elif hide:
            e.set(qn("w:val"), "nil")
        else:
            e.set(qn("w:val"), "single")
            e.set(qn("w:sz"), "4")
            e.set(qn("w:color"), "D0D7DE")
        borders.append(e)
    tcPr.append(borders)


def footer_page_numbers(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    run.font.size = Pt(8.5)
    run.font.color.rgb = MUTED
    f1 = OxmlElement("w:fldChar"); f1.set(qn("w:fldCharType"), "begin")
    it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve")
    it.text = "PAGE"
    f2 = OxmlElement("w:fldChar"); f2.set(qn("w:fldCharType"), "end")
    run._r.append(f1); run._r.append(it); run._r.append(f2)


TOKEN_RE = re.compile(
    r"\*\*\*(.+?)\*\*\*"                        # 1 bold+italic
    r"|\*\*(.+?)\*\*"                           # 2 bold
    r"|`([^`]+)`"                               # 3 code
    r"|(?<![\w*])\*([^*\n]+?)\*(?![\w*])"       # 4 italic
    r"|(?<!!)\[([^\]\n]+)\]\(([^)\s]+)\)"       # 5 link text, 6 link target
    r"|<(https?://[^>\s]+)>")                   # 7 bare autolink

BLOCK_START_RE = re.compile(r"^(#{1,6}\s|[-*+]\s|\d+[.)]\s|>|\||```|!\[)")


def is_block_start(s):
    return bool(BLOCK_START_RE.match(s)) or bool(
        re.fullmatch(r"-{3,}|\*{3,}|_{3,}", s))


def join_wrapped(lines):
    """Merge hard-wrapped source lines into logical paragraphs."""
    out, cur = [], []
    for ln in lines:
        s = ln.strip()
        if not s:
            if cur:
                out.append(" ".join(cur)); cur = []
            continue
        if s.startswith(("- ", "* ")) or re.match(r"^\d+[.)]\s", s):
            if cur:
                out.append(" ".join(cur))
            cur = [s]
            continue
        if s.startswith("#"):
            if cur:
                out.append(" ".join(cur)); cur = []
            out.append(s)
            continue
        cur.append(s)
    if cur:
        out.append(" ".join(cur))
    return out


def _emit(par, text, base_size, base_color, bold, italic, code):
    if not text:
        return
    r = par.add_run(text.replace("\u0001", "*"))
    if bold:
        r.bold = True
    if italic:
        r.italic = True
    if code:
        r.font.name = "Consolas"
        r.font.size = Pt((base_size or 10.5) - 0.7)
        r.font.color.rgb = RGBColor(0xA6, 0x26, 0x4F)
        return
    if base_size:
        r.font.size = Pt(base_size)
    if base_color is not None:
        r.font.color.rgb = base_color


def add_inline(par, text, base_size=None, base_color=None,
               bold=False, italic=False, _top=True):
    """Render inline markdown, recursing so nested spans keep both styles."""
    if _top:
        text = text.replace("\\*", "\u0001")
    pos = 0
    for m in TOKEN_RE.finditer(text):
        if m.start() > pos:
            _emit(par, text[pos:m.start()], base_size, base_color,
                  bold, italic, False)
        if m.group(1) is not None:
            add_inline(par, m.group(1), base_size, base_color, True, True, False)
        elif m.group(2) is not None:
            add_inline(par, m.group(2), base_size, base_color, True, italic, False)
        elif m.group(3) is not None:
            _emit(par, m.group(3), base_size, base_color, bold, italic, True)
        elif m.group(5) is not None:
            add_inline(par, m.group(5), base_size, base_color, bold, italic, False)
            target = m.group(6)
            if target.startswith(("http://", "https://")) and target != m.group(5):
                _emit(par, f" ({target})", base_size, MUTED, False, italic, False)
        elif m.group(7) is not None:
            _emit(par, m.group(7), base_size, base_color, bold, italic, False)
        else:
            add_inline(par, m.group(4), base_size, base_color, bold, True, False)
        pos = m.end()
    _emit(par, text[pos:], base_size, base_color, bold, italic, False)


def img_width(path):
    if not HAVE_PIL:
        return Inches(MAX_W)
    with Image.open(path) as im:
        w, h = im.size
    ar = h / w
    width = MAX_W
    if width * ar > MAX_H:
        width = MAX_H / ar
    return Inches(width)


def add_callout(doc, lines, kind="note"):
    palette = {"check": ("E7F7EE", "1A7F37"),
               "warn": ("FFF4E6", "E85D04"),
               "note": ("F1F5F9", "1F6FEB")}
    fill, accent = palette[kind]
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    shade(cell, fill)
    set_cell_borders(cell, left_accent=accent)
    cell.text = ""
    first = True
    for ln in join_wrapped(lines):
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.space_before = Pt(2)
        s = ln.strip()
        if s.startswith("#"):
            lvl = len(s) - len(s.lstrip("#"))
            s = s[lvl:].strip()
            p.paragraph_format.space_before = Pt(4)
            add_inline(p, s, base_size=11.5, bold=True)
            continue
        if s.startswith(("- ", "* ")):
            try:
                p.style = "List Bullet"
            except KeyError:
                pass
            s = s[2:]
        add_inline(p, s, base_size=10)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_code(doc, lines):
    tbl = doc.add_table(rows=1, cols=1)
    cell = tbl.cell(0, 0)
    shade(cell, "F6F8FA")
    set_cell_borders(cell, hide=False)
    cell.text = ""
    first = True
    for ln in lines:
        p = cell.paragraphs[0] if first else cell.add_paragraph()
        first = False
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.line_spacing = 1.0
        r = p.add_run(ln if ln.strip() else " ")
        r.font.name = "Consolas"
        r.font.size = Pt(8.4)
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_table(doc, rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    cells = [c for c in cells
             if not all(re.fullmatch(r":?-{2,}:?", x or "-") for x in c)]
    if not cells:
        return
    ncol = max(len(r) for r in cells)
    tbl = doc.add_table(rows=len(cells), cols=ncol)
    tbl.style = "Table Grid"
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    for ri, row in enumerate(cells):
        for ci in range(ncol):
            cell = tbl.cell(ri, ci)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.space_before = Pt(1)
            add_inline(p, row[ci] if ci < len(row) else "",
                       base_size=9, bold=(ri == 0))
            if ri == 0:
                shade(cell, "1C2B4A")
                for r_ in p.runs:
                    r_.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
            elif ri % 2 == 0:
                shade(cell, "F6F8FA")
    doc.add_paragraph().paragraph_format.space_after = Pt(4)


def add_image(doc, path, caption):
    if not os.path.exists(path):
        p = doc.add_paragraph()
        add_inline(p, f"[missing image: {os.path.basename(path)}]", base_color=WARN)
        return
    doc.add_picture(path, width=img_width(path))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_inline(cap, caption, base_size=9, base_color=MUTED)
    cap.paragraph_format.space_after = Pt(10)


def render_markdown(doc, md, base_dir, h1_offset=0):
    lines = md.split("\n")
    i = 0
    buf_tbl, buf_qt = [], []
    qt_kind = "note"

    def flush_tbl():
        nonlocal buf_tbl
        if buf_tbl:
            add_table(doc, buf_tbl)
            buf_tbl = []

    def flush_qt():
        nonlocal buf_qt, qt_kind
        if buf_qt:
            add_callout(doc, buf_qt, qt_kind)
            buf_qt = []
            qt_kind = "note"

    while i < len(lines):
        ln = lines[i]
        s = ln.strip()

        if s.startswith("```"):
            flush_tbl(); flush_qt()
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i]); i += 1
            add_code(doc, code)
            i += 1
            continue

        if s.startswith("|"):
            flush_qt()
            buf_tbl.append(s); i += 1
            continue
        flush_tbl()

        if s.startswith(">"):
            body = s.lstrip(">").strip()
            low = body.lower()
            if "checkpoint" in low:
                qt_kind = "check"
            elif qt_kind != "check" and any(
                    k in low for k in ("warn", "never", "danger", "do not")):
                qt_kind = "warn"
            buf_qt.append(body); i += 1
            continue
        flush_qt()

        m = re.match(r"!\[(.*?)\]\((.*?)\)", s)
        if m:
            add_image(doc, os.path.normpath(os.path.join(base_dir, m.group(2))),
                      m.group(1))
            i += 1
            continue

        if s.startswith("#"):
            lvl = len(s) - len(s.lstrip("#"))
            txt = s[lvl:].strip()
            lvl = min(lvl + h1_offset, 4)
            h = doc.add_heading(level=lvl)
            add_inline(h, txt)
            for r in h.runs:
                r.font.color.rgb = NAVY if lvl <= 2 else ACCENT
            i += 1
            continue

        if re.fullmatch(r"-{3,}|\*{3,}|_{3,}", s) or not s:
            i += 1
            continue

        mnum = re.match(r"^(\d+)[.)]\s+(.*)", s)
        mbul = re.match(r"^[-*+]\s+(.*)", s)
        indent = len(ln) - len(ln.lstrip())

        cont = []
        j = i + 1
        while j < len(lines):
            nxt = lines[j].strip()
            if not nxt or is_block_start(nxt):
                break
            cont.append(nxt)
            j += 1

        if mbul:
            style = "List Bullet 2" if indent >= 2 else "List Bullet"
            try:
                p = doc.add_paragraph(style=style)
            except KeyError:
                p = doc.add_paragraph(style="List Bullet")
            add_inline(p, " ".join([mbul.group(1)] + cont))
        elif mnum:
            p = doc.add_paragraph(style="List Number")
            add_inline(p, " ".join([mnum.group(2)] + cont))
        else:
            p = doc.add_paragraph()
            add_inline(p, " ".join([s] + cont))
        p.paragraph_format.space_after = Pt(4)
        i = j

    flush_tbl(); flush_qt()


def main():
    doc = Document()
    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(5)

    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = Inches(1.05)
    sec.top_margin = sec.bottom_margin = Inches(0.9)
    footer_page_numbers(sec)

    for _ in range(4):
        doc.add_paragraph()
    for text, size, color, bold, italic in (
            ("DIY Plantar Pressure Insole", 30, NAVY, True, False),
            ("Complete Build Manual", 19, ACCENT, False, False),
            ("Written for someone who has never built anything with electronics",
             11.5, MUTED, False, True)):
        p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(text)
        r.font.size = Pt(size); r.bold = bold; r.italic = italic
        r.font.color.rgb = color

    doc.add_paragraph()
    p = doc.add_paragraph(); p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("ESP32-WROOM-32E   \u00b7   6 force sensors per foot   \u00b7   100 Hz")
    r.font.size = Pt(11); r.font.color.rgb = NAVY

    doc.add_paragraph()
    add_callout(doc, [
        "**Before you start.** Work through the phases in order. Each one ends with a "
        "**Checkpoint** \u2014 a specific thing you should observe. Do not move on until "
        "you see it. Most build failures come from skipping a checkpoint and then trying "
        "to debug five problems at once.",
        "Total build time is roughly **6\u20138 hours**, which splits naturally across two "
        "evenings: software and breadboard first, insole assembly second.",
    ], "note")

    doc.add_page_break()

    h = doc.add_heading(level=1)
    add_inline(h, "Contents")
    for r in h.runs:
        r.font.color.rgb = NAVY

    manual_md = open(os.path.join(DOCS, "00_BUILD_MANUAL.md")).read()
    toc = [l.strip()[2:].strip() for l in manual_md.split("\n")
           if l.strip().startswith("# ") and not l.strip().startswith("##")]
    for entry in toc + ["Appendix A \u2014 Quick Reference",
                        "Appendix B \u2014 Troubleshooting",
                        "Appendix C \u2014 System Wiring Diagram"]:
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(3)
        add_inline(p, entry, base_size=11, bold=True)

    doc.add_page_break()
    render_markdown(doc, manual_md, DOCS)

    for title, fname in (("Appendix A \u2014 Quick Reference", "01_QUICK_REFERENCE.md"),
                         ("Appendix B \u2014 Troubleshooting", "02_TROUBLESHOOTING.md")):
        doc.add_page_break()
        h = doc.add_heading(level=1)
        add_inline(h, title)
        for r in h.runs:
            r.font.color.rgb = NAVY
        body = re.sub(r"\A#\s+.*\n", "", open(os.path.join(DOCS, fname)).read())
        render_markdown(doc, body, DOCS, h1_offset=1)

    doc.add_page_break()
    h = doc.add_heading(level=1)
    add_inline(h, "Appendix C \u2014 System Wiring Diagram")
    for r in h.runs:
        r.font.color.rgb = NAVY
    p = doc.add_paragraph()
    add_inline(p, "The whole system on one page: power, the exact pin map, and what a "
                  "single sensor circuit looks like.")
    add_image(doc, os.path.join(ROOT, "04_full_system_wiring_diagram.png"),
              "System wiring overview (v2 \u2014 matches PROTOCOL.md)")

    doc.save(OUT)
    print("wrote", OUT)
    print("size", round(os.path.getsize(OUT) / 1024 / 1024, 2), "MB")


if __name__ == "__main__":
    main()
