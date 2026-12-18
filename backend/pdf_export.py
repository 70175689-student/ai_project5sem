from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from fpdf import FPDF

from i18n import get_labels
from notes import GeneratedNotes

FONTS_DIR = Path(__file__).resolve().parent / "fonts"
URDU_FONT_PATH = FONTS_DIR / "NotoNaskhArabic-Regular.ttf"


def _has_arabic_script(text: str) -> bool:
    return any("\u0600" <= ch <= "\u06FF" or "\u0750" <= ch <= "\u077F" for ch in text)


def _shape_text(text: str, rtl: bool) -> str:
    if rtl or _has_arabic_script(text):
        return get_display(arabic_reshaper.reshape(text))
    return text


class NotebookPDF(FPDF):
    def __init__(self, footer_text: str, page_label: str = "Page") -> None:
        super().__init__()
        self.footer_text = footer_text
        self.page_label = page_label
        self.set_auto_page_break(auto=True, margin=18)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_font(self.font_family or "Helvetica", size=8)
        self.set_text_color(110, 110, 110)
        self.cell(0, 8, f"{self.footer_text}  |  {self.page_label} {self.page_no()}/{{nb}}", align="C")


def build_notes_pdf(
    notes: GeneratedNotes,
    classroom_name: str,
    lecture_title: str,
    date_str: str,
    language: str,
) -> tuple[bytes, int]:
    """Generate a notebook-style PDF from structured notes (no transcript). Returns (pdf_bytes, page_count)."""
    is_rtl = language == "ur"
    t = get_labels(language)
    pdf = NotebookPDF(footer_text="Classmate AI", page_label=t["page"])
    pdf.alias_nb_pages()

    font_family = "Helvetica"
    if URDU_FONT_PATH.exists():
        pdf.add_font("NotoNaskh", "", str(URDU_FONT_PATH))
        font_family = "NotoNaskh"

    pdf.add_page()
    align = "R" if is_rtl else "L"

    # Cover block
    pdf.set_fill_color(241, 245, 249)
    pdf.set_font(font_family, size=18)
    pdf.cell(0, 12, _shape_text(notes.title or lecture_title, is_rtl), new_x="LMARGIN", new_y="NEXT", align=align, fill=True)
    pdf.set_font(font_family, size=10)
    pdf.set_text_color(71, 85, 105)
    pdf.cell(0, 7, _shape_text(f"{t['classroom']}: {classroom_name}  |  {t['date']}: {date_str}", is_rtl), new_x="LMARGIN", new_y="NEXT", align=align, fill=True)
    pdf.set_text_color(15, 23, 42)
    pdf.ln(5)

    def _heading(title: str) -> None:
        pdf.ln(2)
        pdf.set_font(font_family, size=13)
        pdf.cell(0, 8, _shape_text(title, is_rtl), new_x="LMARGIN", new_y="NEXT", align=align)

    def _bullet(text: str, uncertain: bool = False) -> None:
        pdf.set_x(pdf.l_margin)
        pdf.set_font(font_family, size=10)
        prefix = f"[{t['uncertain']}] " if uncertain else "• "
        pdf.multi_cell(0, 6, _shape_text(f"{prefix}{text}", is_rtl), align=align)

    if notes.main_topic:
        _heading(t["main_topic"])
        _bullet(notes.main_topic)
    if notes.introduction:
        _heading(t["introduction"])
        _bullet(notes.introduction)

    for sec in notes.sections:
        _heading(sec.heading)
        if sec.subheading:
            pdf.set_font(font_family, size=11)
            pdf.cell(0, 7, _shape_text(sec.subheading, is_rtl), new_x="LMARGIN", new_y="NEXT", align=align)
        for pt in sec.points:
            _bullet(pt.text, pt.uncertain)

    if notes.notes:
        _heading(t["notes"])
        for pt in notes.notes:
            _bullet(pt.text, pt.uncertain)

    if notes.definitions:
        _heading(t["definitions"])
        for d in notes.definitions:
            _bullet(f"{d.term}: {d.definition}", d.uncertain)

    if notes.examples:
        _heading(t["examples"])
        for ex in notes.examples:
            _bullet(f"{ex.title}: {ex.description}", ex.uncertain)

    if notes.important_points:
        _heading(t["important_points"])
        for pt in notes.important_points:
            _bullet(pt.text, pt.uncertain)

    if notes.formulas:
        _heading(t["formulas"])
        for pt in notes.formulas:
            _bullet(pt.text, pt.uncertain)

    if notes.summary:
        _heading(t["summary"])
        _bullet(notes.summary)

    if notes.revision_points:
        _heading(t["revision_points"])
        for pt in notes.revision_points:
            _bullet(pt.text, pt.uncertain)

    if notes.announcements:
        pdf.add_page()
        pdf.set_fill_color(254, 243, 199)
        pdf.set_font(font_family, size=13)
        pdf.cell(0, 9, _shape_text(t["important_announcements"], is_rtl), new_x="LMARGIN", new_y="NEXT", align=align, fill=True)
        pdf.set_font(font_family, size=10)
        for ann in notes.announcements:
            date_part = f" ({ann.date})" if ann.date else ""
            ann_type = t.get(ann.type, ann.type.upper())
            pdf.multi_cell(0, 6, _shape_text(f"[{ann_type}]{date_part}: {ann.text}", is_rtl), align=align, fill=True)

    return bytes(pdf.output()), pdf.page_no()
