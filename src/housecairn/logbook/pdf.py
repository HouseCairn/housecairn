"""The logbook set on A4 paper (docs/adr/0112).

The text is set in Bitstream Vera, the font that ships inside reportlab itself: embedded in
the file (as a subset), so that every reader shows the accents of French, and nothing is
fetched. Every text comes from `content` as plain text and is escaped before reportlab reads
it: a name typed as markup (`<img src=…>`, `<a href=…>`, `<font size=…>`) is printed as
typed and does nothing. The file carries no link, no script and no form.
"""

import functools
import io
import os
import unicodedata
from xml.sax.saxutils import escape

import reportlab
from django.utils.translation import gettext as _
from PIL import Image as PilImage
from PIL import UnidentifiedImageError
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import (
    Flowable,
    Image,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from housecairn.logbook.content import Logbook, Section

FONT = "HouseCairnSans"
FONT_BOLD = "HouseCairnSans-Bold"
MARGIN = 16 * mm
WIDTH = A4[0] - 2 * MARGIN
# A photo is drawn at most this wide, two by row.
PHOTO_WIDTH = (WIDTH - 6 * mm) / 2
PHOTO_HEIGHT = 60 * mm
MAX_PHOTO_PIXELS = 4096
SLATE = colors.HexColor("#1F3A3D")
STONE = colors.HexColor("#5F726E")
LINE = colors.HexColor("#C9D1CF")


@functools.cache
def _fonts() -> frozenset[int]:
    """Register the two faces once; the characters they can draw."""
    folder = os.path.join(os.path.dirname(reportlab.__file__), "fonts")
    regular = TTFont(FONT, os.path.join(folder, "Vera.ttf"))
    pdfmetrics.registerFont(regular)
    pdfmetrics.registerFont(TTFont(FONT_BOLD, os.path.join(folder, "VeraBd.ttf")))
    pdfmetrics.registerFontFamily(FONT, normal=FONT, bold=FONT_BOLD)
    return frozenset(regular.face.charToGlyph)


def markup(text: str) -> str:
    """Plain text as reportlab's paragraph markup: escaped, with "?" for a missing glyph."""
    drawable = _fonts()
    return escape("".join(_glyph(c, drawable) for c in text))


def _glyph(char: str, drawable: frozenset[int]) -> str:
    if char == " " or ord(char) in drawable:
        return char
    # A space the font does not have (the narrow no-break space of French amounts) is printed
    # as the no-break space it has, not as a "?".
    if unicodedata.category(char) == "Zs":
        return "\u00a0"
    return "?"


@functools.cache
def _styles() -> dict[str, ParagraphStyle]:
    _fonts()
    body = ParagraphStyle("body", fontName=FONT, fontSize=9.5, leading=12.5)
    return {
        "body": body,
        "title": ParagraphStyle(
            "title", parent=body, fontName=FONT_BOLD, fontSize=18, leading=22, textColor=SLATE
        ),
        "subtitle": ParagraphStyle("subtitle", parent=body, fontSize=11, textColor=STONE),
        "heading": ParagraphStyle(
            "heading",
            parent=body,
            fontName=FONT_BOLD,
            fontSize=12.5,
            leading=16,
            textColor=SLATE,
            spaceBefore=6 * mm,
            spaceAfter=2 * mm,
        ),
        "cell": ParagraphStyle("cell", parent=body, fontSize=8.5, leading=11),
        "head": ParagraphStyle(
            "head", parent=body, fontName=FONT_BOLD, fontSize=8.5, leading=11, textColor=SLATE
        ),
        "small": ParagraphStyle("small", parent=body, fontSize=8, leading=10.5, textColor=STONE),
        "strong": ParagraphStyle("strong", parent=body, fontName=FONT_BOLD, fontSize=10.5),
    }


def _p(text: str, style: str) -> Paragraph:
    return Paragraph(markup(text), _styles()[style])


def _facts(section: Section) -> Flowable:
    rows = [[_p(label, "head"), _p(value, "cell")] for label, value in section.facts]
    table = Table(rows, colWidths=[WIDTH * 0.32, WIDTH * 0.68])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _table(section: Section) -> Flowable:
    rows = [[_p(h, "head") for h in section.headers]]
    rows += [[_p(cell, "cell") for cell in row] for row in section.rows]
    count = max(len(section.headers), 1)
    # The first column, a name or a date, gets a little more room than the others.
    first = WIDTH * (0.3 if count > 3 else 0.4)
    rest = (WIDTH - first) / max(count - 1, 1)
    table = Table(rows, colWidths=[first] + [rest] * (count - 1), repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, SLATE),
                ("LINEBELOW", (0, 1), (-1, -1), 0.4, LINE),
                ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    return table


def _image(data: bytes) -> Image | None:
    """A photo the application already re-encoded; None for anything that does not open."""
    try:
        picture = PilImage.open(io.BytesIO(data))
        picture.load()
    except (UnidentifiedImageError, OSError, ValueError, PilImage.DecompressionBombError):
        return None
    width, height = picture.size
    if not width or not height or max(width, height) > MAX_PHOTO_PIXELS:
        return None
    scale = min(PHOTO_WIDTH / width, PHOTO_HEIGHT / height)
    # Written again as a plain JPEG: what the file holds is pixels, never what came with them.
    again = io.BytesIO()
    picture.convert("RGB").save(again, format="JPEG", quality=85)
    again.seek(0)
    return Image(again, width=width * scale, height=height * scale)


def _photos(section: Section) -> Flowable | None:
    cells = []
    for data, caption in section.photos:
        image = _image(data)
        if image is not None:
            cells.append([image, _p(caption, "small")] if caption else [image])
    if not cells:
        return None
    rows = [cells[i : i + 2] for i in range(0, len(cells), 2)]
    if len(rows[-1]) == 1:
        rows[-1].append([])
    table = Table(rows, colWidths=[WIDTH / 2, WIDTH / 2])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return table


def _more(count: int) -> Paragraph:
    return _p(_("And %(count)s more, not listed.") % {"count": count}, "small")


def story(logbook: Logbook) -> list[Flowable]:
    """What is set on the pages, in order: kept apart from `render` for the tests."""
    flow: list[Flowable] = [_p(logbook.title, "title")]
    if logbook.subtitle:
        flow.append(_p(logbook.subtitle, "subtitle"))
    for section in logbook.sections:
        part: list[Flowable] = [_p(section.title, "heading")]
        if section.paragraphs and section.block == "claim":
            part += [_p(text, "strong") for text in section.paragraphs]
            part.append(Spacer(0, 2 * mm))
        if section.facts:
            part.append(_facts(section))
        if section.rows:
            part.append(_table(section))
        if section.photos:
            photos = _photos(section)
            if photos is not None:
                part.append(photos)
        if section.paragraphs and section.block != "claim":
            part += [_p(text, "body") for text in section.paragraphs]
        if section.more:
            part.append(_more(section.more))
        # A heading never ends a page alone: it stays with the start of its block.
        flow.append(KeepTogether(part[:2]))
        flow += part[2:]
    flow.append(Spacer(0, 8 * mm))
    flow += [_p(line, "small") for line in logbook.footer]
    return flow


def _number_page(canvas: Canvas, document: SimpleDocTemplate) -> None:
    canvas.saveState()
    canvas.setFont(FONT, 7.5)
    canvas.setFillColor(STONE)
    canvas.drawRightString(A4[0] - MARGIN, 9 * mm, str(document.page))
    canvas.restoreState()


def render(logbook: Logbook) -> bytes:
    """The PDF of `logbook`."""
    _fonts()
    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=logbook.title,
        author="HouseCairn",
        creator="HouseCairn",
        subject="",
        pageCompression=1,
    )
    document.build(story(logbook), onFirstPage=_number_page, onLaterPages=_number_page)
    return buffer.getvalue()
