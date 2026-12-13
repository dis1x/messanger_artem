# -*- coding: utf-8 -*-
"""Общая библиотека оформления презентации ART (тёмная тема как в приложении)."""
import os
from PIL import Image
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn, nsdecls
from pptx.oxml import parse_xml
from lxml import etree

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(HERE, "src")

# ---------- палитра ----------
BG      = RGBColor(0x0B, 0x12, 0x20)
BG2     = RGBColor(0x0E, 0x18, 0x2A)
PANEL   = RGBColor(0x14, 0x20, 0x37)
PANEL2  = RGBColor(0x1A, 0x28, 0x44)
STROKE  = RGBColor(0x28, 0x39, 0x5C)
ACCENT  = RGBColor(0x4B, 0x5C, 0xF0)
ACCENT2 = RGBColor(0x7C, 0x8A, 0xFF)
TEXT    = RGBColor(0xF2, 0xF6, 0xFF)
MUTED   = RGBColor(0x93, 0xA2, 0xBE)
DIM     = RGBColor(0x60, 0x70, 0x8E)
GREEN   = RGBColor(0x3D, 0xDC, 0x97)
AMBER   = RGBColor(0xF5, 0xB9, 0x3B)
RED     = RGBColor(0xFF, 0x6B, 0x81)
CYAN    = RGBColor(0x5A, 0xD1, 0xE6)

F = "Segoe UI"
FM = "Consolas"

W, H = 13.333, 7.5
TOTAL = 15


def set_fill_alpha(shape, alpha_pct):
    try:
        spPr = shape.fill._xPr
        srgb = spPr.find(qn("a:solidFill")).find(qn("a:srgbClr"))
        a = etree.SubElement(srgb, qn("a:alpha"))
        a.set("val", str(int(alpha_pct * 1000)))
    except Exception:
        pass


def new_slide(prs, bg=BG):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = bg
    return s


def glow(s, x, y, d, color=ACCENT, alpha=14):
    """Мягкое радиальное свечение (без жёсткой границы)."""
    sh = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    sh.line.fill.background()
    sh.shadow.inherit = False
    spPr = sh._element.spPr
    for tag in ("a:noFill", "a:solidFill", "a:gradFill", "a:blipFill",
                "a:pattFill", "a:grpFill"):
        e = spPr.find(qn(tag))
        if e is not None:
            spPr.remove(e)
    c = str(color)
    xml = (
        f'<a:gradFill {nsdecls("a")} rotWithShape="1">'
        f'<a:gsLst>'
        f'<a:gs pos="0"><a:srgbClr val="{c}"><a:alpha val="{int(alpha * 1000)}"/></a:srgbClr></a:gs>'
        f'<a:gs pos="40000"><a:srgbClr val="{c}"><a:alpha val="{int(alpha * 450)}"/></a:srgbClr></a:gs>'
        f'<a:gs pos="100000"><a:srgbClr val="{c}"><a:alpha val="0"/></a:srgbClr></a:gs>'
        f'</a:gsLst>'
        f'<a:path path="circle"><a:fillToRect l="50000" t="50000" r="50000" b="50000"/></a:path>'
        f'</a:gradFill>'
    )
    gf = parse_xml(xml)
    geom = spPr.find(qn("a:prstGeom"))
    geom.addnext(gf)
    return sh


def card(s, x, y, w, h, fill=PANEL, line=STROKE, radius=0.06, line_w=1.0):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    try:
        sh.adjustments[0] = radius
    except Exception:
        pass
    if fill is None:
        sh.fill.background()
    else:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    if line is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = line
        sh.line.width = Pt(line_w)
    sh.shadow.inherit = False
    sh.text_frame.word_wrap = True
    return sh


def label(s, x, y, w, h, text, size=12, color=TEXT, bold=False, font=F,
          align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line=1.15, spc=None,
          italic=False, wrap=True):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = wrap
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, ln in enumerate(str(text).split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line
        r = p.add_run()
        r.text = ln
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.name = font
        r.font.color.rgb = color
        if spc:
            r._r.get_or_add_rPr().set("spc", str(int(spc * 100)))
    return tb


def bullets(s, x, y, w, h, items, size=12, color=TEXT, gap=8, line=1.22,
            bullet_color=ACCENT2):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = line
        p.space_after = Pt(gap)
        pPr = p._p.get_or_add_pPr()
        pPr.set("marL", str(int(Inches(0.24))))
        pPr.set("indent", str(int(Inches(-0.24))))
        bf = etree.SubElement(pPr, qn("a:buFont")); bf.set("typeface", "Arial")
        bc = etree.SubElement(pPr, qn("a:buChar")); bc.set("char", "•")
        pPr.append(bf); pPr.append(bc)
        # цвет маркера
        try:
            pPr.find(qn("a:buClr")).append(
                etree.Element(qn("a:srgbClr")))
        except Exception:
            pass
        r = p.add_run()
        r.text = item
        r.font.size = Pt(size)
        r.font.name = F
        r.font.color.rgb = color
    return tb


def chip(s, x, y, w, h, text, size=10.5, color=TEXT, fill=PANEL2,
         line=STROKE, bold=False, font=F, radius=0.5):
    sh = card(s, x, y, w, h, fill=fill, line=line, radius=radius, line_w=1.0)
    tf = sh.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.name = font
    r.font.color.rgb = color
    return sh


def header(s, eyebrow, title, num=None, sub=None):
    """Шапка контентного слайда."""
    glow(s, 10.6, -1.5, 5.2, ACCENT, 9)
    label(s, 0.7, 0.52, 9.0, 0.2, eyebrow.upper(), 10, ACCENT2, bold=True, spc=2.4)
    label(s, 0.7, 0.78, 10.6, 0.62, title, 29, TEXT, bold=True, line=1.0)
    bar = card(s, 0.7, 1.42, 0.62, 0.045, fill=ACCENT, line=None, radius=0.5)
    if sub:
        label(s, 1.45, 1.31, 9.4, 0.3, sub, 11.5, MUTED)
    if num is not None:
        footer(s, num)


def footer(s, num):
    ln = s.shapes.add_connector(1, Inches(0.7), Inches(7.0), Inches(12.63), Inches(7.0))
    ln.line.color.rgb = STROKE
    ln.line.width = Pt(0.75)
    label(s, 0.7, 7.1, 8.0, 0.24, "ART · учебный мессенджер ВКИ НГУ", 9, DIM)
    label(s, 9.63, 7.1, 3.0, 0.24, f"{num:02d} / {TOTAL:02d}", 9, DIM, align=PP_ALIGN.RIGHT)


def shot(s, name, x, y, w, crop=None, frame=True, line=STROKE):
    """Скриншот с рамкой. crop = (left, right, top, bottom) в долях исходника."""
    path = os.path.join(SRC, name)
    iw, ih = Image.open(path).size
    cl, cr, ct, cb = crop or (0, 0, 0, 0)
    vw, vh = iw * (1 - cl - cr), ih * (1 - ct - cb)
    h = w * vh / vw
    if frame:
        card(s, x - 0.055, y - 0.055, w + 0.11, h + 0.11, fill=PANEL, line=line, radius=0.03)
    p = s.shapes.add_picture(path, Inches(x), Inches(y), Inches(w), Inches(h))
    p.crop_left, p.crop_right, p.crop_top, p.crop_bottom = cl, cr, ct, cb
    return h


def shot_h(s, name, x, y, w, crop=None):
    """Высота картинки без отрисовки (для расчётов)."""
    iw, ih = Image.open(os.path.join(SRC, name)).size
    cl, cr, ct, cb = crop or (0, 0, 0, 0)
    vw, vh = iw * (1 - cl - cr), ih * (1 - ct - cb)
    return w * vh / vw


def code(s, x, y, w, h, lines, size=10.5, title=None):
    """Тёмная панель кода. lines = список строк; строка = str или list[(text, color)]"""
    card(s, x, y, w, h, fill=RGBColor(0x07, 0x0D, 0x18), line=STROKE, radius=0.03)
    top = y
    if title:
        label(s, x + 0.22, y + 0.16, w - 0.4, 0.22, title.upper(), 8.5, DIM, bold=True, spc=1.8)
        top = y + 0.46
        ln = s.shapes.add_connector(1, Inches(x + 0.01), Inches(top - 0.08),
                                    Inches(x + w - 0.01), Inches(top - 0.08))
        ln.line.color.rgb = STROKE
        ln.line.width = Pt(0.75)
    tb = s.shapes.add_textbox(Inches(x + 0.22), Inches(top), Inches(w - 0.44),
                              Inches(y + h - top - 0.1))
    tf = tb.text_frame
    tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, ln in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = 1.05
        segs = [(ln, MUTED)] if isinstance(ln, str) else ln
        for text, col in segs:
            r = p.add_run()
            r.text = text
            r.font.size = Pt(size)
            r.font.name = FM
            r.font.color.rgb = col
    return tb


def notes(s, text):
    s.notes_slide.notes_text_frame.text = text


def num_badge(s, x, y, d, text, color=ACCENT, size=13):
    sh = card(s, x, y, d, d, fill=color, line=None, radius=0.5)
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = str(text)
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.name = F
    r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    return sh


def arrow_right(s, x, y, w, h, color=ACCENT):
    sh = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    sh.line.fill.background(); sh.shadow.inherit = False
    return sh


def arrow_down(s, x, y, w, h, color=ACCENT):
    sh = s.shapes.add_shape(MSO_SHAPE.DOWN_ARROW, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb = color
    sh.line.fill.background(); sh.shadow.inherit = False
    return sh


def photo_box(s, x, y, w, h, fill=PANEL, line=STROKE):
    """Пустая рамка для будущего скриншота (если фото нет)."""
    from pptx.enum.text import MSO_ANCHOR as A
    sh = card(s, x, y, w, h, fill=fill, line=line, radius=0.03)
    sh.line.dash_style = 4
    return sh
