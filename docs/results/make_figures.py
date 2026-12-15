"""Build the results figures (PNG + SVG) for the report and slides.

    .venv/Scripts/python docs/results/make_figures.py      # needs matplotlib (pip install matplotlib)

Reads only the scored eval runs below and the seed letters (all made-up test data). No model calls:
the redaction figure re-runs the local OCR redaction step on two seed pages.
"""
from __future__ import annotations

import json
import textwrap
import statistics
import sys
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figures"
RUNS = {"dev": "20261209-173000-dev-combined", "test": "20261209-172956-test"}

# ---- design tokens (dataviz reference palette, light mode; validated with validate_palette.py) ----
INK, INK2, GRID, BASE, SURFACE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#ffffff"
SERIES = {"dev": "#257de0", "test": "#f47230"}                       # slot 1, 2
SETUP_NAMES = {"dual": "Dual reader (A + B)", "single_A": "Reader A only (Opus)",
               "single_B": "Reader B only (Sonnet)"}
OUTCOMES = ["auto_ok", "expected_review", "false_alarm", "caught", "silent_error"]   # fixed order
OUT_COLOR = {"auto_ok": "#257de0", "expected_review": "#00b894", "false_alarm": "#f2a600",
             "caught": "#6a4ce2", "silent_error": "#dc3c3d"}
OUT_LABEL = {"auto_ok": "Auto-passed (correct)", "expected_review": "Expected review",
             "false_alarm": "False alarm", "caught": "Error caught",
             "silent_error": "Silent error"}
OUT_SHORT = {"auto_ok": "OK", "expected_review": "REV", "false_alarm": "FA",
             "caught": "CAUGHT", "silent_error": "SILENT"}
OUT_TEXT = {"auto_ok": "#ffffff", "expected_review": INK, "false_alarm": INK,
            "caught": "#ffffff", "silent_error": "#ffffff"}
FIELDS = ["donor_name", "address", "amount", "donation_date", "frequency", "tributes"]
FIELD_LABEL = {"donor_name": "Donor name", "address": "Address", "amount": "Amount",
               "donation_date": "Date", "frequency": "Frequency", "tributes": "In-memory / honor text"}
SEED_LABEL = {"Donation-scan": "Sample 1", "Donation-scan-2": "Sample 2"}

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 13, "text.color": INK,
    "axes.edgecolor": BASE, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 15,
    "axes.titleweight": "semibold", "axes.titlecolor": INK, "axes.titlelocation": "left",
    "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "svg.fonttype": "none",
})
W, H, DPI = 12.8, 7.2, 160      # 16:9, 2048 x 1152 px


# ---------------------------------------------------------------- data
def load(split: str) -> list[dict]:
    return json.loads((ROOT / "evals" / "runs" / RUNS[split] / "scores.json").read_text(encoding="utf-8"))


DATA = {s: load(s) for s in RUNS}
PRICE_PER_LETTER = statistics.mean(r["est_api_cost_usd"] for r in DATA["test"])   # all 32 test letters


def outcome_counts(split: str, setup: str) -> Counter:
    return Counter(r[setup]["outcome"] for r in DATA[split])


def field_acc(split: str, setup: str = "dual") -> dict[str, float]:
    rows = DATA[split]
    return {f: sum(r[setup]["correct"][f] for r in rows) / len(rows) for f in FIELDS}


# ---------------------------------------------------------------- helpers
def new_fig(title: str, subtitle: str = "", h: float = H):
    fig = plt.figure(figsize=(W, h), dpi=DPI)
    fig.text(0.04, 0.95, title, fontsize=22, fontweight="semibold", va="top")
    if subtitle:
        fig.text(0.04, 0.95 - 0.62 / h, subtitle, fontsize=13.5, color=INK2, va="top")
    return fig


def footnote(fig, text: str) -> None:
    fig.text(0.04, 0.03, text, fontsize=10.5, color=INK2, va="bottom")


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=DPI)
    fig.savefig(OUT / f"{name}.svg")
    plt.close(fig)
    print("wrote", name)


def recessive(ax, axis: str = "x") -> None:
    ax.grid(axis=axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def bar(ax, x0: float, y0: float, x1: float, y1: float, color: str, end: str, r_pt: float = 3.0) -> None:
    """Rectangle with 4px-ish rounded corners on the data end only ('top' or 'right'); square at the baseline.
    Corner radius is converted from points to data units per axis, so call after limits and layout are fixed."""
    fig = ax.figure
    bb = ax.get_position()
    ax_w_pt, ax_h_pt = bb.width * fig.get_figwidth() * 72, bb.height * fig.get_figheight() * 72
    (xa, xb), (ya, yb) = ax.get_xlim(), ax.get_ylim()
    rx, ry = r_pt * abs(xb - xa) / ax_w_pt, r_pt * abs(yb - ya) / ax_h_pt
    if end == "right":
        rx, ry = min(rx, (x1 - x0) / 2), min(ry, (y1 - y0) / 2)
        verts = [(x0, y0), (x1 - rx, y0), (x1, y0), (x1, y0 + ry), (x1, y1 - ry), (x1, y1), (x1 - rx, y1),
                 (x0, y1), (x0, y0)]
    else:
        rx, ry = min(rx, (x1 - x0) / 2), min(ry, (y1 - y0) / 2)
        verts = [(x0, y0), (x1, y0), (x1, y1 - ry), (x1, y1), (x1 - rx, y1), (x0 + rx, y1), (x0, y1),
                 (x0, y1 - ry), (x0, y0)]
    codes = [MPath.MOVETO, MPath.LINETO, MPath.CURVE3, MPath.CURVE3, MPath.LINETO, MPath.CURVE3,
             MPath.CURVE3, MPath.LINETO, MPath.CLOSEPOLY]
    if end != "right":
        codes = [MPath.MOVETO, MPath.LINETO, MPath.LINETO, MPath.CURVE3, MPath.CURVE3, MPath.LINETO,
                 MPath.CURVE3, MPath.CURVE3, MPath.CLOSEPOLY]
    ax.add_patch(PathPatch(MPath(verts, codes), facecolor=color, edgecolor="none"))


def legend_row(fig, items: list[tuple[str, str]], y: float, x: float = 0.04, marker: str = "s") -> None:
    """Legend as a row of swatch + ink-coloured label in figure coordinates; widths are measured, not guessed."""
    r = fig.canvas.get_renderer()
    inv = fig.transFigure.inverted()
    for label, color in items:
        fig.text(x, y, "■" if marker == "s" else "●", color=color, fontsize=16, va="center")
        t = fig.text(x + 0.018, y, label, fontsize=12.5, color=INK, va="center")
        bb = inv.transform(t.get_window_extent(r))
        x = bb[1][0] + 0.03


# ---------------------------------------------------------------- 1. headline tiles
def fig_hero() -> None:
    t = DATA["test"]
    n = len(t)
    c = outcome_counts("test", "dual")
    wrong = c["caught"] + c["silent_error"]
    secs = statistics.mean(r["duration_s"] for r in t)
    cost = statistics.mean(r["est_api_cost_usd"] for r in t)
    tiles = [
        ("0", "silent errors", f"{n} test letters, unseen during\ndevelopment. Every wrong\n"
                               "reading went to a person."),
        (f"{c['caught']}/{wrong}", "wrong readings caught", "Flagged NEEDS REVIEW, with\nthe reasons, before "
                                                         "anything\nis entered."),
        (f"${cost:.3f}", "per letter", f"Claude API list price.\nAbout ${cost * 500:.0f} a month\nat 500 letters."),
        (f"{secs:.0f} s", "per letter, end to end", "Both readers run in parallel.\nNo staff time unless\n"
                                                    "flagged."),
    ]
    fig = new_fig("Donation letter intake: test-set results",
                  "Scanned donation letters -> 6 fields -> email to the gift-processing list")
    for i, (big, label, note) in enumerate(tiles):
        x = 0.04 + i * 0.235
        fig.patches.append(FancyBboxPatch((x, 0.26), 0.215, 0.5, boxstyle="round,pad=0,rounding_size=0.012",
                                          transform=fig.transFigure, facecolor="#f6f6f6", edgecolor="none"))
        fig.text(x + 0.02, 0.71, big, fontsize=54, fontweight="semibold", va="top",
                 color=INK)
        fig.text(x + 0.02, 0.535, label, fontsize=15, fontweight="semibold", va="top")
        fig.text(x + 0.02, 0.475, note, fontsize=12, color=INK2, va="top", linespacing=1.5)
    footnote(fig, f"Run {RUNS['test']} - dual-reader set-up (Reader A: Claude Opus, Reader B: Claude Sonnet). "
                  "All letters are made-up test data written by hand by 3 people.")
    save(fig, "01_headline_tiles")


# ---------------------------------------------------------------- 2. four-outcome matrix
def fig_matrix() -> None:
    fig = new_fig("Four outcomes: what matters is the bottom-left cell",
                  "Was the reading right?  x  Did a person look at it?   Dual-reader set-up")
    for k, split in enumerate(["dev", "test"]):
        c = outcome_counts(split, "dual")
        n = len(DATA[split])
        x0, y0, cw, ch = 0.14 + k * 0.45, 0.16, 0.18, 0.27
        fig.text(x0, y0 + 2 * ch + 0.09, f"{split.capitalize()} set  ({n} letters)", fontsize=16,
                 fontweight="semibold")
        fig.text(x0 + cw / 2, y0 + 2 * ch + 0.03, "Not sent to a person", ha="center", fontsize=11.5, color=INK2)
        fig.text(x0 + 1.5 * cw, y0 + 2 * ch + 0.03, "Sent to a person", ha="center", fontsize=11.5, color=INK2)
        if k == 0:
            fig.text(x0 - 0.015, y0 + 1.5 * ch, "Read\ncorrectly", ha="right", va="center", fontsize=12, color=INK2)
            fig.text(x0 - 0.015, y0 + 0.5 * ch, "Read\nwrong", ha="right", va="center", fontsize=12, color=INK2)
        cells = [
            (0, 1, [("auto_ok", c["auto_ok"])]),
            (1, 1, [("expected_review", c["expected_review"]), ("false_alarm", c["false_alarm"])]),
            (0, 0, [("silent_error", c["silent_error"])]),
            (1, 0, [("caught", c["caught"])]),
        ]
        for col, row, parts in cells:
            cx, cy = x0 + col * cw, y0 + row * ch
            danger = parts[0][0] == "silent_error"
            fig.patches.append(FancyBboxPatch(
                (cx + 0.004, cy + 0.007), cw - 0.008, ch - 0.014, boxstyle="round,pad=0,rounding_size=0.01",
                transform=fig.transFigure, facecolor="#fdecec" if danger else "#f6f6f6",
                edgecolor=OUT_COLOR["silent_error"] if danger else "none", linewidth=1.5))
            for j, (o, v) in enumerate(parts):
                yy = cy + ch * (0.62 if len(parts) == 1 else 0.74 - j * 0.42)
                fig.text(cx + 0.02, yy, str(v), fontsize=40 if len(parts) == 1 else 30, fontweight="semibold",
                         va="center", color=OUT_COLOR["silent_error"] if danger else INK)
                fig.text(cx + 0.02, yy - (0.075 if len(parts) == 1 else 0.06), ("✕ " if danger else "") +
                         OUT_LABEL[o], fontsize=12, va="center", color=INK)
    footnote(fig, "Expected review = the letter genuinely needs a person (e.g. amounts disagree, special "
                  "instructions). False alarm = correct reading but flagged anyway (costs reviewer time, not accuracy).")
    save(fig, "02_outcome_matrix")


# ---------------------------------------------------------------- 3. silent errors by set-up
def fig_silent() -> None:
    fig = new_fig("Which reader matters more than how many",
                  "Silent errors (wrong reading, auto-passed, nobody looks) by set-up. Lower is better.")
    ax = fig.add_axes([0.08, 0.17, 0.86, 0.56])
    setups = list(SETUP_NAMES)
    ymax = 6
    ax.set_xlim(-0.6, len(setups) - 0.4)
    ax.set_ylim(0, ymax)
    recessive(ax, "y")
    ax.set_yticks(range(0, ymax + 1))
    ax.set_xticks(range(len(setups)), [SETUP_NAMES[s] for s in setups], fontsize=13.5, color=INK)
    ax.spines["left"].set_visible(False)
    bw = 0.3
    for i, s in enumerate(setups):
        for j, split in enumerate(["dev", "test"]):
            v = outcome_counts(split, s)["silent_error"]
            n = len(DATA[split])
            x = i + (j - 0.5) * (bw + 0.02)
            if v:
                bar(ax, x - bw / 2, 0, x + bw / 2, v, SERIES[split], "top")
            ax.text(x, v + 0.12, f"{v}" + (f" of {n}" if v else ""), ha="center", va="bottom", fontsize=13,
                    fontweight="semibold" if v else "normal", color=INK)
    ax.set_ylabel("letters")
    legend_row(fig, [(f"Dev set ({len(DATA['dev'])} letters, prompts tuned here)", SERIES["dev"]),
                     (f"Test set ({len(DATA['test'])} letters, run once)", SERIES["test"])], y=0.79)
    footnote(fig, "Single-reader numbers re-apply the rules to one reading from the same runs (like-for-like). On test, "
                  "Reader A alone gave exactly the dual outcomes; on dev it had fewer false alarms (4 vs 8).")
    save(fig, "03_silent_errors_by_setup")


# ---------------------------------------------------------------- 4. outcome mix (100% stacked)
def fig_mix() -> None:
    fig = new_fig("Where each letter ended up",
                  "Share of letters by outcome. Reader B alone auto-passes more, but 5 of those were wrong.")
    rows = [(split, s) for split in ["test", "dev"] for s in SETUP_NAMES]
    ax = fig.add_axes([0.25, 0.10, 0.71, 0.62])
    ax.set_xlim(0, 1)
    ax.set_ylim(len(rows) - 0.4 + 0.6, -0.6)
    ax.axis("off")
    gap = 0.003
    for i, (split, s) in enumerate(rows):
        yy = i + (0.6 if split == "dev" else 0)
        c = outcome_counts(split, s)
        n = len(DATA[split])
        x = 0.0
        for o in OUTCOMES:
            v = c[o]
            if not v:
                continue
            w = v / n
            ax.add_patch(Rectangle((x + gap, yy - 0.32), w - 2 * gap, 0.64, facecolor=OUT_COLOR[o],
                                   edgecolor="none"))
            if w > 0.025:
                ax.text(x + w / 2, yy, str(v), ha="center", va="center", fontsize=12.5,
                        color=OUT_TEXT[o], fontweight="semibold")
            x += w
        fig_y = ax.transData.transform((0, yy))
        fx, fy = fig.transFigure.inverted().transform(fig_y)
        fig.text(0.235, fy, SETUP_NAMES[s], ha="right", va="center", fontsize=13)
    for split, yy in [("test", -0.75), ("dev", 3 - 0.15)]:
        fx, fy = fig.transFigure.inverted().transform(ax.transData.transform((0, yy)))
        fig.text(0.04, fy, f"{split.capitalize()} set ({len(DATA[split])} letters)", fontsize=14,
                 fontweight="semibold", va="center")
    legend_row(fig, [(OUT_LABEL[o], OUT_COLOR[o]) for o in OUTCOMES], y=0.80, x=0.04)
    footnote(fig, "Numbers in the bars are letter counts. Silent error is the only outcome where a wrong value "
                  "would be emailed without a person checking it.")
    save(fig, "04_outcome_mix")


# ---------------------------------------------------------------- 5. field accuracy dot plot
def fig_fields() -> None:
    fig = new_fig("Accuracy per field",
                  "Share of letters where the value in the email matches the hand-checked label (dual set-up)")
    ax = fig.add_axes([0.24, 0.14, 0.7, 0.58])
    acc = {s: field_acc(s) for s in RUNS}
    ax.set_xlim(0.6, 1.02)
    ax.set_ylim(len(FIELDS) - 0.5, -0.5)
    recessive(ax, "x")
    ax.spines["left"].set_visible(False)
    ax.set_yticks(range(len(FIELDS)), [FIELD_LABEL[f] for f in FIELDS], fontsize=13.5, color=INK)
    ax.set_xticks([0.6, 0.7, 0.8, 0.9, 1.0], ["60%", "70%", "80%", "90%", "100%"])
    for i, f in enumerate(FIELDS):
        a, b = acc["dev"][f], acc["test"][f]
        ax.plot([a, b], [i, i], color=BASE, linewidth=2, zorder=1)
        for split, v, dy in [("dev", a, -0.28), ("test", b, 0.32)]:
            ax.scatter([v], [i], s=110, color=SERIES[split], zorder=3, edgecolor=SURFACE, linewidth=2)
        n_t = len(DATA["test"])
        ax.text(b - 0.006 if b < a else b + 0.006, i + 0.3, f"{round(b * n_t)}/{n_t}", fontsize=11.5,
                color=INK2, ha="right" if b < a else "left", va="center")
    legend_row(fig, [("Dev set", SERIES["dev"]), ("Test set", SERIES["test"])], y=0.79, x=0.04, marker="o")
    footnote(fig, "Test misses: 1 letter failed safe at redaction (all fields empty, sent to a person), 3x '$40' "
                  "read as 4000, and tribute text that must match character for character (e.g. 'memery', 'Russo').")
    save(fig, "05_field_accuracy")


# ---------------------------------------------------------------- 6. per-letter grid
def fig_grid(split: str) -> None:
    rows = DATA[split]
    seeds = list(dict.fromkeys(r["seed"] for r in rows))
    setups = list(SETUP_NAMES)
    fig = new_fig(f"Every {split} letter, every set-up",
                  "Rows: hand-written letter. Columns: original + 3 degraded copies (random mix of blur, rotation, "
                  "low resolution, JPEG, noise, faint ink, photo angle).")
    by = {(r["seed"], r["file"].split("__v")[1][0] if "__v" in r["file"] else "0"): r for r in rows}
    left, top = 0.13, 0.76
    cw, ch, pw = 0.062, min(0.075, 0.56 / len(seeds)), 0.29
    for k, s in enumerate(setups):
        px = left + k * pw
        fig.text(px, top + 0.02, SETUP_NAMES[s], fontsize=13.5, fontweight="semibold")
        for j, lab in enumerate(["orig", "v1", "v2", "v3"]):
            fig.text(px + j * cw + cw / 2, top - 0.005, lab, ha="center", va="top", fontsize=10.5, color=INK2)
        for i, seed in enumerate(seeds):
            y = top - 0.04 - (i + 1) * ch
            if k == 0:
                fig.text(left - 0.01, y + ch / 2, SEED_LABEL.get(seed, seed), ha="right", va="center", fontsize=12)
            for j, v in enumerate("0123"):
                r = by.get((seed, v))
                if r is None:
                    continue
                o = r[s]["outcome"]
                fig.patches.append(FancyBboxPatch((px + j * cw + 0.002, y + 0.004), cw - 0.004, ch - 0.008,
                                                  boxstyle="round,pad=0,rounding_size=0.004",
                                                  transform=fig.transFigure, facecolor=OUT_COLOR[o],
                                                  edgecolor="none"))
                fig.text(px + j * cw + cw / 2, y + ch / 2, OUT_SHORT[o], ha="center", va="center",
                         fontsize=8.5 if len(OUT_SHORT[o]) > 3 else 10, color=OUT_TEXT[o], fontweight="semibold")
    legend_row(fig, [(f"{OUT_SHORT[o]} = {OUT_LABEL[o]}", OUT_COLOR[o]) for o in OUTCOMES], y=0.09, x=0.04)
    note = {"dev": "Sample 1/2 = the two scans provided with the task. Prompts and rules were tuned on these letters.",
            "test": "Test set run once, after development was frozen. S12 v1 failed safe at redaction "
                    "(a date OCR'd as a long number), so it was never sent to a model."}[split]
    footnote(fig, note)
    save(fig, f"06_letter_grid_{split}")


# ---------------------------------------------------------------- 7. review reasons
REASON_LABEL = {
    "LOW_CONFIDENCE": "A reader marked a field hard to read", "READERS_DISAGREE": "The two readers disagree",
    "TRIBUTE_UNCERTAIN": "Tribute text not fully legible", "AMOUNT_INCONSISTENT": "Amounts on the page disagree",
    "MISSING": "A required field is missing", "ADDRESS_UNVERIFIED": "Address could not be checked",
    "LETTER_HAS_INSTRUCTIONS": "Letter has special instructions", "AMOUNT_UNVERIFIED": "Amount not cross-checked",
    "DATE_SUSPICIOUS": "Date looks wrong", "REDACTION_CHECK_FAILED": "Redaction check failed (fail safe)",
}


def fig_reasons() -> None:
    cnt = {s: Counter(c for r in DATA[s] for c in r["dual"]["reason_codes"]) for s in RUNS}
    codes = sorted(set(cnt["dev"]) | set(cnt["test"]), key=lambda c: -(cnt["dev"][c] + cnt["test"][c]))
    fig = new_fig("Why letters were sent to a person",
                  "Letters flagged by each rule (dual set-up). One letter can trigger several rules.")
    ax = fig.add_axes([0.36, 0.13, 0.58, 0.6])
    xmax = max(max(cnt[s].values()) for s in RUNS) + 3
    ax.set_xlim(0, xmax)
    ax.set_ylim(len(codes) - 0.4, -0.6)
    recessive(ax, "x")
    ax.spines["left"].set_visible(False)
    ax.set_yticks(range(len(codes)), [REASON_LABEL.get(c, c) for c in codes], fontsize=12.5, color=INK)
    bh = 0.36
    for i, c in enumerate(codes):
        for j, split in enumerate(["dev", "test"]):
            v = cnt[split][c]
            y = i + (j - 0.5) * (bh + 0.03)
            if v:
                bar(ax, 0, y - bh / 2, v, y + bh / 2, SERIES[split], "right")
            ax.text(v + 0.25, y, str(v), va="center", fontsize=11, color=INK2)
    ax.set_xlabel("letters")
    ax.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(5))
    legend_row(fig, [(f"Dev ({len(DATA['dev'])} letters)", SERIES["dev"]),
                     (f"Test ({len(DATA['test'])} letters)", SERIES["test"])], y=0.79, x=0.04)
    footnote(fig, "Every rule is a plain, deterministic check written in code (config/rules.yaml); "
                  "the model only reads, it never decides whether a letter is safe to auto-send.")
    save(fig, "07_review_reasons")


# ---------------------------------------------------------------- 8. example catches
def fig_catches() -> None:
    cards = [
        ("S03  -  amount on the reply form", "Written: 40.00", "Reader A: 4000   |   Reader B: 40.00",
         "Readers disagree on amount + A marked it partly legible -> sent to a person.", "caught"),
        ("S09 v1  -  surname in a tribute", "Written: ... my brother Anthony Russo",
         "Reader A: Anthony Rusgo   |   Reader B: Anthony Russo",
         "Tribute not fully legible + readers disagree -> sent to a person.", "caught"),
        ("S12 v2  -  donor's own spelling", "Written: In loving memery of our dear Grandma Rosé",
         "Both readers 'fixed' it to memory (B also: Rose)",
         "Accent differs -> readers disagree -> person. Reader B alone would have auto-sent it.", "caught"),
        ("S12 v1  -  redaction re-check", "OCR saw a long number after masking",
         "(a date read as 'DATE12312020')", "Pipeline stops before any model call. Status FAILED -> person. "
         "Fails safe by design.", "caught"),
    ]
    fig = new_fig("What a catch looks like", "Real examples from the test set")
    for i, (head, written, got, how, o) in enumerate(cards):
        col, row = i % 2, i // 2
        x, y = 0.04 + col * 0.47, 0.45 - row * 0.33
        fig.patches.append(FancyBboxPatch((x, y), 0.45, 0.29, boxstyle="round,pad=0,rounding_size=0.012",
                                          transform=fig.transFigure, facecolor="#f6f6f6", edgecolor="none"))
        fig.patches.append(Rectangle((x, y + 0.02), 0.005, 0.25, transform=fig.transFigure,
                                     facecolor=OUT_COLOR[o], edgecolor="none"))
        fig.text(x + 0.025, y + 0.25, head, fontsize=15, fontweight="semibold", va="top")
        fig.text(x + 0.025, y + 0.18, written, fontsize=13, va="top")
        fig.text(x + 0.025, y + 0.135, got, fontsize=13, va="top", color=INK)
        fig.text(x + 0.025, y + 0.08, textwrap.fill(how, 62), fontsize=11.5, va="top", color=INK2,
                 linespacing=1.4)
    footnote(fig, "All four are 'Error caught': the value was wrong, but the email was marked NEEDS REVIEW "
                  "and listed the reasons, so a person checked it before entry.")
    save(fig, "08_example_catches")


# ---------------------------------------------------------------- 9. redaction before / after
def fig_redaction() -> None:
    sys.path.insert(0, str(ROOT / "src"))
    from donation_intake.config import load_config
    from donation_intake.preprocess import load_pages
    from donation_intake.redact import redact_page
    import cv2

    cfg = load_config()
    picks = [("S03", 0, "Card payment section of the reply form"), ("S04", 0, "Account / routing line of the check")]
    fig = new_fig("Bank and card numbers never leave the machine",
                  "Masked locally before the scan is sent to a model, then re-checked by OCR")
    for k, (seed, page, cap) in enumerate(picks):
        img = load_pages(ROOT / "evals" / "data" / "seeds" / f"{seed}.pdf")[page]
        red, rep = redact_page(img, cfg.rules)
        boxes = [m["box"] for m in rep.masked]
        x0 = max(0, min(b[0] for b in boxes) - 60)
        x1 = min(img.shape[1], max(b[2] for b in boxes) + 300)
        y0 = max(0, min(b[1] for b in boxes) - 120)
        y1 = min(img.shape[0], max(b[3] for b in boxes) + 80)
        for j, (im, tag) in enumerate([(img, "Before"), (red, "After  (re-check passed)" if rep.check_passed
                                                         else "After  (re-check FAILED)")]):
            ax = fig.add_axes([0.04 + j * 0.47, 0.47 - k * 0.37, 0.45, 0.27])
            ax.imshow(cv2.cvtColor(im[y0:y1, x0:x1], cv2.COLOR_BGR2RGB), aspect="auto")
            ax.set_xticks([])
            ax.set_yticks([])
            for sp in ax.spines.values():
                sp.set_visible(True)
                sp.set_color(BASE)
            ax.set_title(f"{tag}  -  {seed}: {cap}", fontsize=12.5, fontweight="normal", color=INK, pad=6)
    footnote(fig, "Made-up test data (fake numbers). Rules: digit runs of 7+, card fields found by label "
                  "(config/rules.yaml). If anything number-like survives, the letter is FAILED.")
    save(fig, "09_redaction_before_after")


# ---------------------------------------------------------------- 10. time and cost per letter (small multiples)
def fig_time_cost() -> None:
    fig = new_fig("Time and cost per letter",
                  "Each dot is one letter. Two separate panels, one per measure.")
    specs = [("duration_s", "Seconds per letter (end to end)", 0, 300, lambda v: f"{v:.0f} s"),
             ("est_api_cost_usd", "Estimated API cost per letter (USD, list price)", 0, 0.32, lambda v: f"${v:.3f}")]
    for k, (key, title, lo, hi, fmt) in enumerate(specs):
        ax = fig.add_axes([0.14 + k * 0.45, 0.16, 0.38, 0.56])
        ax.set_title(title, fontsize=13.5, pad=10)
        ax.set_xlim(lo, hi)
        ax.set_ylim(1.6, -0.6)
        recessive(ax, "x")
        ax.spines["left"].set_visible(False)
        ax.set_yticks([0, 1], ["Dev", "Test"] if k == 0 else ["", ""], fontsize=13.5, color=INK)
        for i, split in enumerate(["dev", "test"]):
            vals = [r[key] for r in DATA[split] if r["duration_s"] > 10]     # skip the redaction-failed letter
            jitter = [((h * 0.6180339) % 1 - 0.5) * 0.36 for h in range(len(vals))]
            ax.scatter(vals, [i + j for j in jitter], s=42, color=SERIES[split], alpha=0.85,
                       edgecolor=SURFACE, linewidth=1)
            m = statistics.mean(vals)
            ax.plot([m, m], [i - 0.3, i + 0.3], color=INK, linewidth=2)
            ax.text(m, i - 0.36, f"mean {fmt(m)}", ha="center", va="bottom", fontsize=11, color=INK)
    footnote(fig, "S12 v1 (6.8 s, $0) is left out here because it stopped at redaction before any model call; with it, "
                  "the test means are 93 s and $0.165. Cost = measured tokens x Claude API list prices.")
    save(fig, "10_time_cost_per_letter")


# ---------------------------------------------------------------- 11. monthly cost projection
def fig_monthly() -> None:
    fig = new_fig("Monthly running cost",
                  f"Letters per month x ${PRICE_PER_LETTER:.3f} per letter (test-set average)")
    ax = fig.add_axes([0.1, 0.15, 0.84, 0.6])
    vols = [0, 1500]
    ax.set_xlim(0, 1500)
    ax.set_ylim(0, 270)
    recessive(ax, "y")
    ax.spines["left"].set_visible(False)
    ax.plot(vols, [v * PRICE_PER_LETTER for v in vols], color=SERIES["dev"], linewidth=2)
    for v in [100, 250, 500, 1000]:
        c = v * PRICE_PER_LETTER
        ax.scatter([v], [c], s=70, color=SERIES["dev"], edgecolor=SURFACE, linewidth=2, zorder=3)
        ax.text(v, c + 9, f"{v} letters\n${c:,.0f}/mo", ha="center", va="bottom", fontsize=12,
                fontweight="semibold" if v == 500 else "normal")
    ax.set_xlabel("letters per month")
    ax.set_ylabel("USD per month")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v:.0f}"))
    footnote(fig, "Model cost only. Excludes reviewer time. A cheaper Reader B or "
                  "skipping Reader B on clean letters would cut this, at a measured safety cost (see silent errors).")
    save(fig, "11_monthly_cost")


# ---------------------------------------------------------------- 12. pipeline diagram
def fig_pipeline() -> None:
    fig = new_fig("How it works", "A fixed pipeline. The model reads; code decides.")
    steps = [
        ("Scan in", "PDF or image\nfrom the inbox", "#f6f6f6"),
        ("Redact locally", "OCR masks bank\nand card numbers,\nthen re-checks", "#f6f6f6"),
        ("Two readers", "Reader A (Opus)\nReader B (Sonnet)\nin parallel", "#eaf2fc"),
        ("Rule checks", "Words = figures?\nReaders agree?\nFields present?", "#f6f6f6"),
        ("Decision", "AUTO_OK\nNEEDS_REVIEW\nFAILED", "#f6f6f6"),
        ("Email + audit", "Fixed template,\nconfigurable list,\nSQLite log", "#f6f6f6"),
    ]
    n = len(steps)
    bw, gap, y, bh = 0.13, 0.026, 0.33, 0.36
    for i, (head, body, fill) in enumerate(steps):
        x = 0.04 + i * (bw + gap)
        fig.patches.append(FancyBboxPatch((x, y), bw, bh, boxstyle="round,pad=0,rounding_size=0.012",
                                          transform=fig.transFigure, facecolor=fill, edgecolor="none"))
        fig.text(x + 0.012, y + bh - 0.04, f"{i + 1}", fontsize=13, color=INK2, va="top")
        fig.text(x + 0.012, y + bh - 0.1, head, fontsize=15, fontweight="semibold", va="top")
        fig.text(x + 0.012, y + bh - 0.17, body, fontsize=11.5, color=INK2, va="top", linespacing=1.5)
        if i < n - 1:
            fig.text(x + bw + gap / 2, y + bh / 2, "→", fontsize=20, color=INK2, ha="center", va="center")
    fig.text(0.04, 0.22, "Only step 3 uses a model, and it sees the redacted page only.  "
                         "Every email subject contains \"Sami Luu\".  Nothing is sent while dry_run is on.",
             fontsize=12.5, color=INK)
    footnote(fig, "Current set-up: the Claude API (backend: anthropic_api in config/settings.yaml).")
    save(fig, "12_pipeline")


# ---------------------------------------------------------------- tables for the report
def print_tables() -> None:
    for split in RUNS:
        print(f"\n[{split}]")
        for s in SETUP_NAMES:
            c = outcome_counts(split, s)
            print(s, {o: c[o] for o in OUTCOMES})
        print("fields", {f: f"{v:.3f}" for f, v in field_acc(split).items()})


if __name__ == "__main__":
    fig_hero()
    fig_matrix()
    fig_silent()
    fig_mix()
    fig_fields()
    fig_grid("test")
    fig_grid("dev")
    fig_reasons()
    fig_catches()
    fig_time_cost()
    fig_monthly()
    fig_pipeline()
    fig_redaction()
    print_tables()
