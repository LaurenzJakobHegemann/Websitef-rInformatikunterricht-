"""Langfassung als Word-Datei zum Weiterschreiben.

Aufruf:  python scripts/build_word.py   ->  docs/druck/langfassung.docx

Braucht zusätzlich python-docx (pip install python-docx), pandoc, node mit Playwright und für die
Seitenzahlen im Inhaltsverzeichnis LibreOffice. Schrift, Zeilenabstand und Ränder wie in der
PDF-Fassung (scripts/build_druck.py), offene Stellen sind hinterlegt.
"""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Cm, Mm, Pt, RGBColor
from docx.text.paragraph import Paragraph
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import build_druck as druck  # noqa: E402

from pipeline import brand as b  # noqa: E402

FIGURES = ROOT / "docs" / "abbildungen"
TARGET = druck.OUT / "langfassung.docx"
FONT = "Arial"
NAVY, MUTED = (RGBColor.from_string(c.lstrip("#").upper()) for c in (b.NAVY, b.MUTED))
LIGHT, LINE = "E4EDF4", "C9D5DF"
TEXT_WIDTH = 16.0  # cm between the margins
MAX_HEIGHT = 9.2  # cm, figures
FIGURE_RE = re.compile(r"\]\(abbildungen/([\w-]+)\.(png|svg)\)")
HEADING_RE = re.compile(r"^(#{2,3}) (.+?)(?: \{([^}]*)\})?$", re.M)
SKIP_TOC = "Inhaltsverzeichnis"
FORMULA = '::: {custom-style="Formel"}\n*d*~Luftlinie~ · 1,3 ≤ *R*\n:::'
CHAR = 0.19  # cm, about the width of one letter in 10 pt
# order of the child elements in the Word standard (only those that occur here)
ORDER = {
    "pPr": "pStyle keepNext keepLines pageBreakBefore widowControl numPr pBdr shd tabs spacing ind "
    "contextualSpacing jc outlineLvl rPr sectPr",
    "rPr": "rStyle rFonts b bCs i iCs caps smallCaps strike color spacing sz szCs highlight u shd "
    "vertAlign lang",
    "tcPr": "tcW gridSpan vMerge tcBorders shd noWrap tcMar vAlign",
    "tblPr": "tblStyle tblW jc tblInd tblBorders tblLayout tblCellMar tblLook tblCaption",
    "trPr": "cantSplit tblHeader",
    "style": "name aliases basedOn next link uiPriority semiHidden unhideWhenUsed qFormat locked "
    "rsid pPr rPr tblPr trPr tcPr tblStylePr",
    "settings": "zoom embedSystemFonts proofState stylePaneFormatFilter doNotTrackMoves "
    "defaultTabStop autoHyphenation drawingGridHorizontalSpacing drawingGridVerticalSpacing "
    "displayHorizontalDrawingGridEvery displayVerticalDrawingGridEvery characterSpacingControl "
    "savePreviewPicture footnotePr endnotePr compat rsids mathPr themeFontLang clrSchemeMapping "
    "decimalSymbol listSeparator",
}


def svg_to_png(svg: Path, target: Path) -> None:
    """Draw an SVG figure with the project fonts (three times the size of the page)."""
    html = (
        f"<style>{druck.fonts_css()}body{{margin:0}}svg{{display:block;width:680px}}</style>"
        f"{svg.read_text(encoding='utf-8')}"
    )
    source = target.with_suffix(".html")
    source.write_text(html, encoding="utf-8")
    script = (
        "const {chromium}=require('playwright');(async()=>{const [s,o]=process.argv.slice(1);"
        "const b=await chromium.launch();const p=await b.newPage({deviceScaleFactor:3});"
        "await p.goto(s);await p.evaluate(()=>document.fonts.ready);"
        "await p.locator('svg').first().screenshot({path:o});await b.close()})()"
    )
    subprocess.run(["node", "-e", script, source.as_uri(), str(target)], check=True)


def prepare(body: str, folder: Path) -> str:
    """Markdown for pandoc: numbered sources, marked open points, figures with a fixed width."""

    def figure(match: re.Match[str]) -> str:
        path = FIGURES / f"{match.group(1)}.{match.group(2)}"
        if path.suffix == ".svg":
            png = folder / f"{path.stem}.png"
            svg_to_png(path, png)
            path = png
        width, height = Image.open(path).size
        return f"]({path}){{width={min(TEXT_WIDTH, MAX_HEIGHT * width / height):.1f}cm}}"

    text = druck.mark_open_points(druck.number_citations(body))
    text = re.sub(r"\$\$.*?\$\$", FORMULA, text, flags=re.S)
    text = text.replace("{.todo}", '{custom-style="Offen"}')
    return druck.UNIT_RE.sub("\u00a0", FIGURE_RE.sub(figure, text))


def table_of_contents(headings: list[tuple[int, str]], pages: dict[str, int]) -> str:
    """Word field with ready-made entries; Word can update it like any table of contents."""
    rows = []
    for i, (level, title) in enumerate(headings):
        start = (
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve">'
            ' TOC \\o "1-2" \\h \\z \\u </w:instrText></w:r>'
            '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        )
        end = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        rows.append(
            f'<w:p><w:pPr><w:pStyle w:val="TOC{level}"/></w:pPr>{start if i == 0 else ""}'
            f"<w:r><w:t>{escape(title)}</w:t></w:r><w:r><w:tab/></w:r>"
            f"<w:r><w:t>{pages.get(title, '')}</w:t></w:r>"
            f"{end if i == len(headings) - 1 else ''}</w:p>"
        )
    return "```{=openxml}\n" + "".join(rows) + "\n```"


# --------------------------------------------------------------------------- styles


def set_font(style, size: float, bold: bool | None = None, color: RGBColor = NAVY) -> None:
    style.font.name, style.font.size, style.font.color.rgb = FONT, Pt(size), color
    fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
    for attr in list(fonts.attrib):  # theme fonts would win over the name
        if "Theme" in attr:
            del fonts.attrib[attr]
    for kind in ("ascii", "hAnsi", "cs", "eastAsia"):
        fonts.set(qn(f"w:{kind}"), FONT)
    if bold is not None:
        style.font.bold = bold
        style.font.italic = False


def set_space(style, before: float, after: float, line: float) -> None:
    fmt = style.paragraph_format
    fmt.space_before, fmt.space_after = Pt(before), Pt(after)
    fmt.line_spacing_rule, fmt.line_spacing = WD_LINE_SPACING.MULTIPLE, line


def style_of(doc, name: str, base: str = "Normal", kind: int = 1):
    names = {s.name: s for s in doc.styles}
    if name in names:
        return names[name]
    style = doc.styles.add_style(name, kind)
    if kind == 1:
        style.base_style = doc.styles[base]
    return style


def sort_children(root) -> None:
    """Put the child elements in the order of the standard, otherwise Word may refuse the file."""
    for tag, names in ORDER.items():
        rank = {
            qn(f"m:{name}" if name == "mathPr" else f"w:{name}"): i
            for i, name in enumerate(names.split())
        }
        for element in root.iter(qn(f"w:{tag}")):
            element[:] = sorted(element, key=lambda e: rank.get(e.tag, len(rank)))
            for child in element:
                child.tail = None  # pandoc leaves a stray ">" in one of its styles


def shade(properties, fill: str) -> None:
    properties.append(
        parse_xml(f'<w:shd {nsdecls("w")} w:val="clear" w:color="auto" w:fill="{fill}"/>')
    )


def apply_styles(doc) -> None:
    for name in ("Normal", "Body Text", "First Paragraph"):
        style = style_of(doc, name)
        set_font(style, 10)
        set_space(style, 0, 5, 1.5)
        style.paragraph_format.widow_control = True
    set_font(style_of(doc, "Compact"), 10)
    set_space(style_of(doc, "Compact"), 0, 2, 1.5)
    for name, size, before in (("Heading 1", 15, 16), ("Heading 2", 11.5, 11)):
        set_font(style_of(doc, name), size, bold=True)
        set_space(style_of(doc, name), before, 4, 1.1)
        style_of(doc, name).paragraph_format.keep_with_next = True
    for name in ("Image Caption", "Table Caption", "Tabellentitel"):
        style = style_of(doc, name)
        set_font(style, 10, bold=False, color=MUTED)
        set_space(
            style, 4 if name != "Tabellentitel" else 8, 8 if name == "Image Caption" else 3, 1.1
        )
    style_of(doc, "Tabellentitel").paragraph_format.keep_with_next = True
    figure = style_of(doc, "Captioned Figure")
    set_space(figure, 6, 0, 1.0)
    figure.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    figure.paragraph_format.keep_with_next = True
    cell = style_of(doc, "Tabellentext")
    set_font(cell, 10)
    set_space(cell, 2, 2, 1.1)
    box = style_of(doc, "Block Text")
    set_font(box, 10)
    set_space(box, 0, 10, 1.2)
    box.paragraph_format.left_indent = box.paragraph_format.right_indent = Cm(0.2)
    shade(box.element.get_or_add_pPr(), LIGHT)
    for level, indent in ((1, 0), (2, 0.6)):
        toc = style_of(doc, f"toc {level}")
        toc.element.set(qn("w:styleId"), f"TOC{level}")
        set_font(toc, 10, bold=level == 1)
        set_space(toc, 4 if level == 1 else 0, 0, 1.25)
        toc.paragraph_format.left_indent = Cm(indent)
        toc.paragraph_format.tab_stops.add_tab_stop(
            Cm(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS
        )
    formula = style_of(doc, "Formel")
    set_font(formula, 11)
    set_space(formula, 3, 8, 1.5)
    formula.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(style_of(doc, "Verbatim Char", kind=2), 10)
    todo = style_of(doc, "Offen", kind=2)
    shade(todo.element.get_or_add_rPr(), "FFF2A8")


def column_widths(texts: list[list[str]]) -> list[float]:
    """Every column fits its longest word; the rest goes to the columns with the most text."""
    columns = list(zip(*texts, strict=True))
    least = [CHAR * max(max(map(len, t.split()), default=1) for t in col) + 0.3 for col in columns]
    wish = [min(CHAR * max(map(len, col)) + 0.3, 9.0) for col in columns]
    rest = TEXT_WIDTH - sum(least)
    more = [max(w - m, 0.01) for w, m in zip(wish, least, strict=True)]
    return [m + rest * x / sum(more) for m, x in zip(least, more, strict=True)]


def format_tables(doc) -> None:
    for table in doc.tables:
        rows = len(table.rows)
        widths = column_widths([[cell.text for cell in row.cells] for row in table.rows])
        after = table._tbl.getnext()  # some space between the table and the next paragraph
        if after is not None and after.tag == qn("w:p"):
            Paragraph(after, doc).paragraph_format.space_before = Pt(9)
        table.autofit = False
        properties = table._tbl.tblPr
        for tag in ("w:tblW", "w:tblBorders", "w:tblCellMar"):
            for old in properties.findall(qn(tag)):
                properties.remove(old)
        properties.append(
            parse_xml(
                f'<w:tblW {nsdecls("w")} w:w="{round(TEXT_WIDTH / 2.54 * 1440)}" w:type="dxa"/>'
            )
        )
        properties.append(
            parse_xml(
                f'<w:tblBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="4" w:color="{LINE}"/>'
                f'<w:insideH w:val="single" w:sz="4" w:color="{LINE}"/></w:tblBorders>'
            )
        )
        properties.append(
            parse_xml(
                f'<w:tblCellMar {nsdecls("w")}><w:left w:w="0" w:type="dxa"/>'
                '<w:right w:w="90" w:type="dxa"/></w:tblCellMar>'
            )
        )
        for col, width in zip(table._tbl.tblGrid.findall(qn("w:gridCol")), widths, strict=True):
            col.set(qn("w:w"), str(round(width / 2.54 * 1440)))
        for r, row in enumerate(table.rows):
            row_properties = row._tr.get_or_add_trPr()
            row_properties.append(OxmlElement("w:cantSplit"))
            if r == 0 and row_properties.find(qn("w:tblHeader")) is None:
                row_properties.append(OxmlElement("w:tblHeader"))
            for c, cell in enumerate(row.cells):
                cell.width = Cm(widths[c])
                for paragraph in cell.paragraphs:
                    paragraph.style = doc.styles["Tabellentext"]
                    if r < rows - 1 and rows < 10:  # long tables may continue on the next page
                        paragraph.paragraph_format.keep_with_next = True
                    for run in paragraph.runs:
                        run.bold = True if r == 0 else run.bold
                if r == 0:
                    cell._tc.get_or_add_tcPr().append(
                        parse_xml(
                            f'<w:tcBorders {nsdecls("w")}><w:bottom w:val="single" w:sz="10" '
                            f'w:color="{b.NAVY.lstrip("#")}"/></w:tcBorders>'
                        )
                    )


def page_number(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run()
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        element = OxmlElement("w:fldChar" if kind else "w:instrText")
        if kind:
            element.set(qn("w:fldCharType"), kind)
        else:
            element.text = text
        run._r.append(element)
    run.font.size, run.font.name, run.font.color.rgb = Pt(10), FONT, MUTED


def title_page(doc, meta: dict, folder: Path) -> None:
    """Title page in front of the first paragraph, same content as in the PDF."""
    first = doc.paragraphs[0]
    images = {}
    for name in ("logo", "herz"):
        images[name] = folder / f"{name}.png"
        svg_to_png(ROOT / "web" / "public" / "brand" / f"{name}.svg", images[name])

    def add(text: str = "", size: float = 12, bold: bool = False, before: float = 0, after=0):
        paragraph = first.insert_paragraph_before(style=doc.styles["Normal"])
        set_space(paragraph, before, after, 1.15)
        if text:
            run = paragraph.add_run(text)
            run.font.size, run.font.bold = Pt(size), bold
        return paragraph

    add().add_run().add_picture(str(images["logo"]), width=Cm(6))
    add(meta["wettbewerb"], 12, after=90).runs[0].font.color.rgb = MUTED
    add().add_run().add_picture(str(images["herz"]), width=Cm(5.5))
    add(meta["title"], 44, bold=True, before=24, after=6)
    add(meta["subtitle"], 17, after=120)
    for line in meta["cover_foot"]:
        paragraph = add(line, 12, after=2)
        if line.startswith("["):
            paragraph.runs[0].style = doc.styles["Offen"]
    first.paragraph_format.page_break_before = True


# ---------------------------------------------------------------------------- build


def build(pages: dict[str, int]) -> list[str]:
    """Write the file once; returns the titles that belong in the table of contents."""
    meta, body = druck.split_front_matter((druck.DOCS / "langfassung.md").read_text("utf-8"))
    found = [
        (len(level) - 1, title, attrs or "") for level, title, attrs in HEADING_RE.findall(body)
    ]
    headings = [(level, title) for level, title, _ in found if title != SKIP_TOC]
    new_page = {title for _, title, attrs in found if ".new-page" in attrs}
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        text = prepare(body, folder).replace("{{TOC}}", table_of_contents(headings, pages))
        raw = folder / "roh.docx"
        subprocess.run(
            ["pandoc", "-f", "markdown", "-t", "docx", "--shift-heading-level-by=-1", "-o", raw],
            input=text,
            text=True,
            check=True,
        )
        doc = Document(str(raw))
        apply_styles(doc)
        for paragraph in doc.paragraphs:
            name, content = paragraph.style.name, paragraph.text.strip()
            if name.startswith("Heading") and content in new_page:
                paragraph.paragraph_format.page_break_before = True
            if content == SKIP_TOC:  # not part of the table of contents
                outline = OxmlElement("w:outlineLvl")
                outline.set(qn("w:val"), "9")
                paragraph._p.get_or_add_pPr().append(outline)
            if re.match(r"Tabelle \d+:", content):
                paragraph.style = doc.styles["Tabellentitel"]
        format_tables(doc)
        title_page(doc, meta, folder)
        section = doc.sections[0]
        section.page_width, section.page_height = Mm(210), Mm(297)
        section.left_margin = section.right_margin = section.top_margin = Mm(25)
        section.bottom_margin, section.footer_distance = Mm(20), Mm(9)
        section.header_distance, section.gutter = Mm(12), 0
        section.different_first_page_header_footer = True
        page_number(section.footer.paragraphs[0])
        hyphenation = OxmlElement("w:autoHyphenation")
        doc.settings.element.find(qn("w:defaultTabStop")).addnext(hyphenation)
        for lang in doc.styles.element.iter(qn("w:lang")):
            lang.set(qn("w:val"), "de-DE")
        for root in (doc.element, doc.styles.element, doc.settings.element):
            sort_children(root)
        for nsid in doc.part.numbering_part.element.iter(qn("w:nsid")):
            nsid.set(qn("w:val"), nsid.get(qn("w:val")).zfill(8))
        core = doc.core_properties
        core.title, core.author, core.language = "Defi-Lücke", "Team Defi-Lücke", "de-DE"
        TARGET.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(TARGET))
    return [title for _, title in headings]


def find_pages(titles: list[str], folder: Path) -> dict[str, int]:
    """Page of every heading in the finished file (LibreOffice), {} if it is not installed."""
    command = ["soffice", "--headless", "--convert-to", "pdf", "--outdir", str(folder), str(TARGET)]
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=120)
    except (FileNotFoundError, subprocess.SubprocessError):
        print("LibreOffice fehlt: Inhaltsverzeichnis in Word mit F9 aktualisieren.")
        return {}
    dump = subprocess.run(
        ["pdftotext", "-layout", str(folder / f"{TARGET.stem}.pdf"), "-"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    pages: dict[str, int] = {}
    sheets = [re.sub(r"\s+", " ", sheet) for sheet in dump.split("\f")]
    start = next(i for i, s in enumerate(sheets) if SKIP_TOC in s)
    for title in titles:
        for i, sheet in enumerate(sheets):
            if i != start and title in sheet:
                pages[title] = i + 1
                break
    return pages


def main() -> None:
    titles = build({})
    with tempfile.TemporaryDirectory() as tmp:
        pages = find_pages(titles, Path(tmp))
    if pages:
        missing = [t for t in titles if t not in pages]
        if missing:
            print("Ohne Seitenzahl:", ", ".join(missing))
        build(pages)
        counted = pages["Quellen- und Literaturverzeichnis"] - pages["Fachliche Kurzfassung"]
        print(f"Gezählte Seiten: {counted} von höchstens {druck.MAX_PAGES}")
    print(TARGET.relative_to(ROOT))


if __name__ == "__main__":
    main()
