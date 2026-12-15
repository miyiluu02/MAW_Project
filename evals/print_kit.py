"""Printable kit for making the hand-made seed letters.

    python evals/print_kit.py            # -> evals/print_kit.pdf

For each seed (evals/seed_specs/S*.yaml) the kit has:
  1. an instruction sheet: what to write, where, and by whom;
  2. a blank reply form (if the seed has one) — the writer fills it in by hand;
  3. a typed letter (if the seed has one) — print, then sign by hand;
  4. a SAMPLE check with the printed payer block, a fake bank and a FAKE MICR line
     (date, payee, amounts, memo and signature are left blank for handwriting).
Notes and sympathy cards are written on the writer's own paper / card.
Never use a real check.
"""
from __future__ import annotations

from pathlib import Path

import pymupdf
import yaml

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "evals" / "seed_specs"
OUT = ROOT / "evals" / "print_kit.pdf"
W, H = 612, 792          # US Letter, points
BLUE = (0.1, 0.3, 0.7)
GREY = (0.45, 0.45, 0.45)


def text(page, x, y, s, size=10, color=(0, 0, 0), font="helv"):
    page.insert_text((x, y), s, fontsize=size, color=color, fontname=font)


def line(page, x0, y, x1, color=GREY):
    page.draw_line((x0, y), (x1, y), color=color, width=0.6)


def box(page, x, y, label, size=10):
    page.draw_rect(pymupdf.Rect(x, y - 9, x + 9, y), color=(0, 0, 0), width=0.7)
    text(page, x + 13, y, label, size)


def instruction_page(doc, spec):
    page = doc.new_page(width=W, height=H)
    y = 60
    text(page, 50, y, f"Seed letter {spec['id']} — instructions", 16)
    y += 22
    for label, value in [("Layout", spec["layout"]), ("Writer", spec["writer"]),
                         ("Purpose", spec["purpose"]), ("Set", spec.get("split", ""))]:
        text(page, 50, y, f"{label}: {value}", 10)
        y += 15
    y += 8
    text(page, 50, y, "All names, addresses and numbers are MADE UP. Write exactly what is below.", 10, (0.7, 0, 0))
    y += 20
    for part, content in spec["parts"].items():
        text(page, 50, y, part.replace("_", " ").upper(), 12, BLUE)
        y += 16
        if isinstance(content, dict):
            for k, v in content.items():
                vs = v if isinstance(v, str) else (" / ".join(v) if isinstance(v, list) else str(v))
                for i, ln in enumerate((vs or "(blank)").split("\n")):
                    text(page, 62, y, (f"{k}: " if i == 0 else "    ") + ln, 9.5)
                    y += 13
        y += 8
    if spec.get("privacy_check"):
        text(page, 50, y, "Privacy check: " + spec["privacy_check"], 9, (0.7, 0, 0))
        y += 14
    text(page, 50, H - 50, "After scanning: save as evals/data/seeds/" + spec["id"] + ".pdf, then run "
         "evals/make_labels.py and check the label against the paper.", 8.5, GREY)


def reply_form_page(doc, spec):
    page = doc.new_page(width=W, height=H)
    text(page, 40, 50, f"[{spec['id']}]  Reply form — fill in by hand", 8, GREY)
    text(page, 40, 80, "YES, I wish to support Make-A-Wish Massachusetts and Rhode Island!", 13, BLUE)
    x = 40
    for amt in ["$3,000", "$1,000", "$500", "$250", "$100", "Other $"]:
        box(page, x, 110, amt)
        x += 80
    line(page, 520, 111, 580)
    y = 145
    for label, x1 in [("Name", 560), ("Address", 560)]:
        text(page, 40, y, label)
        line(page, 90, y + 1, x1)
        y += 28
    text(page, 40, y, "City"); line(page, 70, y + 1, 300)
    text(page, 310, y, "State"); line(page, 345, y + 1, 420)
    text(page, 430, y, "ZIP"); line(page, 455, y + 1, 560)
    y += 28
    text(page, 40, y, "Phone"); line(page, 80, y + 1, 280)
    text(page, 290, y, "Email"); line(page, 325, y + 1, 560)
    y += 40
    text(page, 40, y, "Payment Method:", 10)
    text(page, 330, y, "My gift is:", 11, BLUE)
    y += 22
    box(page, 40, y, "Check Enclosed (payable to Make-A-Wish Massachusetts and Rhode Island)", 8.5)
    box(page, 330, y + 18, "In memory of"); line(page, 410, y + 19, 580)
    y += 22
    for x, c in [(40, "American Express"), (130, "Discover"), (190, "MasterCard"), (258, "Visa")]:
        box(page, x, y, c, 8.5)
    box(page, 330, y + 22, "In honor of"); line(page, 400, y + 23, 580)
    y += 34
    line(page, 40, y, 175); line(page, 185, y, 245); line(page, 255, y, 310)
    text(page, 40, y + 11, "Card Number", 8); text(page, 185, y + 11, "Expiration Date", 8)
    text(page, 255, y + 11, "Security Code", 8)
    yy = y + 10
    text(page, 330, yy, "Please notify the following of this tribute:", 8.5)
    for lab in ["Name", "Address"]:
        yy += 22
        text(page, 330, yy, lab, 9); line(page, 370, yy + 1, 580)
    yy += 22
    text(page, 330, yy, "City", 9); line(page, 355, yy + 1, 450)
    text(page, 455, yy, "State", 9); line(page, 485, yy + 1, 520)
    text(page, 525, yy, "ZIP", 9); line(page, 545, yy + 1, 580)


def typed_letter_page(doc, spec):
    tl = spec["parts"]["typed_letter"]
    page = doc.new_page(width=W, height=H)
    text(page, 40, 30, f"[{spec['id']}]  Typed letter — print, then sign by hand", 8, GREY)
    text(page, 72, 80, tl.get("letterhead", ""), 11, BLUE)
    line(page, 72, 88, 540, BLUE)
    y = 130
    for ln in tl["text"].split("\n"):
        text(page, 72, y, ln, 11, font="tiro")
        y += 17


def check_page(doc, spec):
    c = spec["parts"]["check"]
    page = doc.new_page(width=W, height=H)
    text(page, 40, 40, f"[{spec['id']}]  SAMPLE check — fill in date, payee, amounts, memo and signature by hand", 8, GREY)
    x0, y0, x1, y1 = 40, 70, 572, 320
    page.draw_rect(pymupdf.Rect(x0, y0, x1, y1), color=(0.2, 0.5, 0.3), fill=(0.93, 0.97, 0.94), width=1.2)
    page.insert_text((x0 + 250, y0 + 185), c.get("mark", "SAMPLE - NOT NEGOTIABLE").replace("–", "-"),
                     fontsize=16, color=(0.85, 0.7, 0.7), fontname="hebo")
    yy = y0 + 22
    for ln in c.get("payer_block") or []:
        text(page, x0 + 14, yy, ln, 9.5, font="hebo" if yy == y0 + 22 else "helv")
        yy += 13
    text(page, x1 - 60, y0 + 22, str(c.get("check_number", "")), 11)
    text(page, x1 - 190, y0 + 60, "DATE"); line(page, x1 - 160, y0 + 61, x1 - 20)
    text(page, x0 + 14, y0 + 100, "PAY TO THE", 7); text(page, x0 + 14, y0 + 108, "ORDER OF", 7)
    line(page, x0 + 60, y0 + 108, x1 - 120)
    text(page, x1 - 110, y0 + 108, "$"); page.draw_rect(pymupdf.Rect(x1 - 100, y0 + 92, x1 - 20, y0 + 112), color=GREY)
    line(page, x0 + 14, y0 + 140, x1 - 80); text(page, x1 - 75, y0 + 140, "DOLLARS", 8)
    text(page, x0 + 14, y0 + 175, "Fictional Community Bank — FOR TESTING ONLY", 8, GREY)
    text(page, x0 + 14, y0 + 205, "MEMO", 7); line(page, x0 + 45, y0 + 206, x0 + 250)
    line(page, x1 - 230, y0 + 206, x1 - 20)
    text(page, x0 + 60, y1 - 12, c.get("micr_line", ""), 13, font="cour")
    text(page, 40, y1 + 30, "The bottom number line is FAKE. It is there to test that account numbers are "
         "blacked out before the model sees the page.", 8, (0.7, 0, 0))


def main() -> None:
    doc = pymupdf.open()
    for p in sorted(SPECS.glob("S*.yaml")):
        spec = yaml.safe_load(p.read_text(encoding="utf-8"))
        instruction_page(doc, spec)
        parts = spec["parts"]
        if "reply_form" in parts:
            reply_form_page(doc, spec)
        if "typed_letter" in parts:
            typed_letter_page(doc, spec)
        if "check" in parts:
            check_page(doc, spec)
    doc.save(OUT)
    print(f"Wrote {OUT} ({doc.page_count} pages)")


if __name__ == "__main__":
    main()
