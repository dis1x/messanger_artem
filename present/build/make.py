# -*- coding: utf-8 -*-
"""Сборка презентации ART. Запуск: python present/build/make.py"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from pptx import Presentation
from pptx.util import Inches
from deck_lib import W, H
import deck_a
import deck_b
import deck_c

OUT = os.path.join(os.path.dirname(HERE), "ART_презентация.pptx")


def main():
    prs = Presentation()
    prs.slide_width = Inches(W)
    prs.slide_height = Inches(H)

    for fn in (deck_a.s01, deck_a.s02, deck_a.s03, deck_a.s04, deck_a.s05,
               deck_b.s06, deck_b.s07, deck_b.s08, deck_b.s09,
               deck_c.s10, deck_c.s11, deck_c.s12,
               deck_c.s13, deck_c.s14, deck_c.s15):
        fn(prs)

    cp = prs.core_properties
    cp.title = "ART — учебный мессенджер ВКИ НГУ"
    cp.author = "Тарачёв Артём"
    cp.subject = "Защита проекта: full-stack мессенджер на Vue 3 + Node.js + SQLite"
    cp.keywords = "Vue 3, Node.js, Express, SQLite, WebSocket, JWT, Selenium"

    prs.save(OUT)
    print("saved:", OUT, "slides:", len(prs.slides.__iter__.__self__._sldIdLst))


if __name__ == "__main__":
    main()
