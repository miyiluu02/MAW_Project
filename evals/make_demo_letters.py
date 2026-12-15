"""Make two clean, made-up donation letters for the demo: samples/Demo-pass-1.pdf and Demo-pass-2.pdf.

    python evals/make_demo_letters.py          # Windows: uses the handwriting fonts in C:/Windows/Fonts

The two organization samples always go to review (Donation-scan: the check's cents are easy to misread;
Donation-scan-2: ZIP and city do not match). These two letters have nothing a person needs to check, so
they should come out AUTO_OK and show the full "pass" path:

  Demo-pass-1  reply form + check on one page. One-time $150, "In memory of" on the form, fake MICR line
               (blacked out locally before the model sees it).
  Demo-pass-2  typed letter + check. Monthly $50 ("every month"), "in honor of" in the letter text.

The pages are drawn, rendered at 200 dpi and made to look scanned (slight tilt, blur, noise, JPEG),
then saved as image-only PDFs. All names, addresses and numbers are made up; the checks say SAMPLE and
use a fictional bank. Expected values are in EXPECTED below.
"""
from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "samples"
FONTS = Path("C:/Windows/Fonts")
W, H = 612, 792
BLUE = (0.1, 0.3, 0.7)
GREY = (0.45, 0.45, 0.45)
INK = (0.08, 0.12, 0.42)          # ballpoint blue-black

EXPECTED = {
    "Demo-pass-1": {
        "donor_name": "Emily Chen",
        "address": {"street": "42 Brook Street", "city": "Arlington", "state": "MA", "zip": "02474"},
        "amount": 150.00, "donation_date": "2026-11-18", "frequency": "one-time",
        "tributes": [{"type": "in_memory_of", "verbatim": "Robert Chen", "source": "reply_form"}],
    },
    "Demo-pass-2": {
        "donor_name": "Susan Martin",
        "address": {"street": "18 Hope Street", "city": "Providence", "state": "RI", "zip": "02906"},
        "amount": 50.00, "donation_date": "2026-12-02", "frequency": "recurring",
        "tributes": [{"type": "in_honor_of",
                      "verbatim": "This gift is in honor of my granddaughter, Lily Martin.",
                      "source": "typed_letter"}],
    },
}


class Page:
    def __init__(self, doc: pymupdf.Document, hand: str):
        self.p = doc.new_page(width=W, height=H)
        self.p.insert_font(fontname="hand", fontfile=str(FONTS / hand))

    def text(self, x, y, s, size=10, color=(0, 0, 0), font="helv"):
        self.p.insert_text((x, y), s, fontsize=size, color=color, fontname=font)

    def hand(self, x, y, s, size=15):
        self.p.insert_text((x, y), s, fontsize=size, color=INK, fontname="hand")

    def line(self, x0, y, x1, color=GREY):
        self.p.draw_line((x0, y), (x1, y), color=color, width=0.6)

    def box(self, x, y, label, size=10, ticked=False):
        self.p.draw_rect(pymupdf.Rect(x, y - 9, x + 9, y), color=(0, 0, 0), width=0.7)
        self.text(x + 13, y, label, size)
        if ticked:
            self.p.draw_polyline([(x - 1, y - 5), (x + 3, y + 1), (x + 12, y - 13)], color=INK, width=1.6)


def reply_form(pg: Page, f: dict, top: float = 0) -> None:
    t = lambda y: y + top  # noqa: E731
    pg.text(40, t(50), "YES, I wish to support Make-A-Wish Massachusetts and Rhode Island!", 13, BLUE)
    x = 40
    for amt in ["$3,000", "$1,000", "$500", "$250", "$100", "Other $"]:
        pg.box(x, t(80), amt, ticked=(amt == f["box"]))
        x += 80
    pg.line(500, t(81), 580)
    if f.get("other"):
        pg.hand(505, t(78), f["other"])
    y = t(115)
    for label, value in [("Name", f["name"]), ("Address", f["street"])]:
        pg.text(40, y, label)
        pg.line(90, y + 1, 560)
        pg.hand(100, y - 2, value)
        y += 30
    pg.text(40, y, "City"); pg.line(70, y + 1, 300); pg.hand(80, y - 2, f["city"])
    pg.text(310, y, "State"); pg.line(345, y + 1, 420); pg.hand(360, y - 2, f["state"])
    pg.text(430, y, "ZIP"); pg.line(455, y + 1, 560); pg.hand(465, y - 2, f["zip"])
    y += 30
    pg.text(40, y, "Phone"); pg.line(80, y + 1, 280); pg.hand(90, y - 2, f.get("phone", ""), 13)
    pg.text(290, y, "Email"); pg.line(325, y + 1, 560)
    y += 40
    pg.text(40, y, "Payment Method:", 10)
    pg.text(330, y, "My gift is:", 11, BLUE)
    y += 22
    pg.box(40, y, "Check Enclosed (payable to Make-A-Wish Massachusetts and Rhode Island)", 8.5, ticked=True)
    pg.box(330, y + 18, "In memory of", ticked=bool(f.get("memory")))
    pg.line(410, y + 19, 580)
    if f.get("memory"):
        pg.hand(420, y + 16, f["memory"])
    y += 22
    for x, c in [(40, "American Express"), (130, "Discover"), (190, "MasterCard"), (258, "Visa")]:
        pg.box(x, y, c, 8.5)
    pg.box(330, y + 22, "In honor of"); pg.line(400, y + 23, 580)
    y += 34
    pg.line(40, y, 175); pg.line(185, y, 245); pg.line(255, y, 310)
    pg.text(40, y + 11, "Card Number", 8); pg.text(185, y + 11, "Expiration Date", 8)
    pg.text(255, y + 11, "Security Code", 8)
    yy = y + 10
    pg.text(330, yy, "Please notify the following of this tribute:", 8.5)
    for lab in ["Name", "Address"]:
        yy += 22
        pg.text(330, yy, lab, 9); pg.line(370, yy + 1, 580)
    yy += 22
    pg.text(330, yy, "City", 9); pg.line(355, yy + 1, 450)
    pg.text(455, yy, "State", 9); pg.line(485, yy + 1, 520)
    pg.text(525, yy, "ZIP", 9); pg.line(545, yy + 1, 580)


def check(pg: Page, c: dict, top: float) -> None:
    x0, y0, x1, y1 = 40, top, 572, top + 230
    p = pg.p
    p.draw_rect(pymupdf.Rect(x0, y0, x1, y1), color=(0.2, 0.5, 0.3), fill=(0.93, 0.97, 0.94), width=1.2)
    p.insert_text((x0 + 300, y0 + 158), "SAMPLE - NOT NEGOTIABLE", fontsize=11, color=(0.85, 0.75, 0.75),
                  fontname="hebo")
    yy = y0 + 22
    for i, ln in enumerate(c["payer"]):
        pg.text(x0 + 14, yy, ln, 9.5, font="hebo" if i == 0 else "helv")
        yy += 13
    pg.text(x1 - 60, y0 + 22, c["number"], 11)
    pg.text(x1 - 190, y0 + 60, "DATE"); pg.line(x1 - 160, y0 + 61, x1 - 20); pg.hand(x1 - 150, y0 + 58, c["date"])
    pg.text(x0 + 14, y0 + 96, "PAY TO THE", 7); pg.text(x0 + 14, y0 + 104, "ORDER OF", 7)
    pg.line(x0 + 60, y0 + 104, x1 - 120); pg.hand(x0 + 66, y0 + 101, c["payee"], 13)
    pg.text(x1 - 110, y0 + 104, "$")
    p.draw_rect(pymupdf.Rect(x1 - 100, y0 + 86, x1 - 20, y0 + 108), color=GREY)
    pg.hand(x1 - 94, y0 + 103, c["figures"])
    pg.line(x0 + 14, y0 + 134, x1 - 80); pg.text(x1 - 75, y0 + 134, "DOLLARS", 8)
    pg.hand(x0 + 24, y0 + 131, c["words"])
    pg.text(x0 + 14, y0 + 160, "Fictional Community Bank - FOR TESTING ONLY", 8, GREY)
    pg.text(x0 + 14, y0 + 196, "MEMO", 7); pg.line(x0 + 45, y0 + 197, x0 + 250)
    pg.hand(x0 + 55, y0 + 194, c["memo"], 13)
    pg.line(x1 - 230, y0 + 197, x1 - 20); pg.hand(x1 - 210, y0 + 194, c["signature"], 17)
    pg.text(x0 + 60, y1 - 10, c["micr"], 13, font="cour")


def letter1(doc):
    pg = Page(doc, "segoepr.ttf")
    reply_form(pg, {"box": "Other $", "other": "150.00", "name": "Emily Chen", "street": "42 Brook Street",
                    "city": "Arlington", "state": "MA", "zip": "02474", "phone": "(781) 555-0142",
                    "memory": "Robert Chen"}, top=20)
    check(pg, {"payer": ["EMILY CHEN", "42 BROOK STREET", "ARLINGTON, MA 02474"], "number": "1043",
               "date": "11/18/2026", "payee": "Make-A-Wish Massachusetts and Rhode Island",
               "figures": "150.00", "words": "One hundred fifty and 00/100", "memo": "Donation",
               "signature": "Emily Chen", "micr": "C011000138C 402155660981A 1043"}, top=500)


def letter2(doc):
    pg = Page(doc, "Inkfree.ttf")
    pg.text(72, 70, "Susan Martin", 12, font="tiro")
    pg.text(72, 86, "18 Hope Street", 11, font="tiro")
    pg.text(72, 101, "Providence, RI 02906", 11, font="tiro")
    pg.text(72, 135, "December 2, 2026", 11, font="tiro")
    pg.text(72, 165, "Make-A-Wish Massachusetts and Rhode Island", 11, font="tiro")
    body = [
        "Dear friends at Make-A-Wish,",
        "",
        "Please accept the enclosed check for $50.00. I would like to give $50 every month",
        "from now on, and this check is the first of those monthly gifts.",
        "",
        "This gift is in honor of my granddaughter, Lily Martin.",
        "",
        "Thank you for the joy you bring to children and their families.",
        "",
        "Warm regards,",
    ]
    y = 200
    for ln in body:
        pg.text(72, y, ln, 11, font="tiro")
        y += 17
    pg.hand(80, y + 18, "Susan Martin", 22)
    pg.text(72, y + 40, "Susan Martin", 11, font="tiro")
    check(pg, {"payer": ["SUSAN MARTIN", "18 HOPE STREET", "PROVIDENCE, RI 02906"], "number": "2217",
               "date": "12/2/2026", "payee": "Make-A-Wish Massachusetts and Rhode Island",
               "figures": "50.00", "words": "Fifty and 00/100", "memo": "Monthly gift",
               "signature": "Susan Martin", "micr": "C211370545C 778301254416A 2217"}, top=520)


def scanned(page: pymupdf.Page, seed: int, angle: float) -> bytes:
    """Render, then look like a flatbed scan: slight tilt, mild blur, sensor noise, JPEG."""
    pix = page.get_pixmap(dpi=200)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
    img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    rng = np.random.default_rng(seed)
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    img = cv2.warpAffine(img, m, (w, h), borderValue=(250, 250, 248))
    img = cv2.GaussianBlur(img, (3, 3), 0)
    img = np.clip(img.astype(np.float32) * 0.97 + rng.normal(0, 6, img.shape), 0, 255).astype(np.uint8)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 70])
    return buf.tobytes()


def main() -> None:
    for name, build, seed, angle in [("Demo-pass-1", letter1, 1, 0.8), ("Demo-pass-2", letter2, 2, -1.1)]:
        vector = pymupdf.open()
        build(vector)
        out = pymupdf.open()
        for page in vector:
            out.new_page(width=W, height=H).insert_image(pymupdf.Rect(0, 0, W, H),
                                                         stream=scanned(page, seed, angle))
        path = OUT / f"{name}.pdf"
        out.save(str(path), deflate=True)
        print(f"{path.relative_to(ROOT)}: {len(out)} page(s), {path.stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
