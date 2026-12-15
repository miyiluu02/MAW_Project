"""Model comparison: Opus 5.5 + Sonnet 5.5 vs Sonnet 5.5 + Haiku 5.5 (figures + markdown report).

    .venv/Scripts/python docs/results/compare_models.py        # needs matplotlib; no model calls

Reads the two scored eval runs (evals/runs/*-all-opus-sonnet and *-all-sonnet-haiku, the newest of each),
writes docs/results/figures/compare/*.png|svg and docs/results/Model_Comparison_EN.md.
Both runs: same 56 letters (dev + test, seeds + variants), same prompts and rules, Claude API reader,
effort high, dates checked as of 2026-12-09.
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import make_figures as mf  # noqa: E402  (style, palette and drawing helpers)
from make_figures import (BASE, FIELD_LABEL, FIELDS, INK, INK2, OUT_COLOR, OUT_LABEL, OUT_TEXT,  # noqa: E402
                          OUTCOMES, SURFACE, bar, footnote, legend_row, new_fig, recessive)
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

ROOT = mf.ROOT
OUT = Path(__file__).resolve().parent / "figures" / "compare"
REPORT = Path(__file__).resolve().parent / "Model_Comparison_EN.md"
SPLIT = json.loads(json.dumps(__import__("yaml").safe_load((ROOT / "evals" / "split.yaml").read_text("utf-8"))))
TEST_SEEDS = set(SPLIT["test"])

ARMS = {  # key: (run tag, label, reader A, reader B, colour = categorical slots 1 and 2, validated)
    "opus_sonnet": ("opus-sonnet", "Opus 5.5 + Sonnet 5.5", "Opus 5.5", "Sonnet 5.5", "#257de0"),
    "sonnet_haiku": ("sonnet-haiku", "Sonnet 5.5 + Haiku 5.5", "Sonnet 5.5", "Haiku 5.5", "#f47230"),
}
LETTERS_PER_MONTH = 500


def latest_run(tag: str) -> Path:
    runs = sorted((ROOT / "evals" / "runs").glob(f"*-all-{tag}"))
    if not runs:
        raise SystemExit(f"no run folder for {tag}")
    return runs[-1]


RUN = {k: latest_run(v[0]) for k, v in ARMS.items()}
DATA = {k: json.loads((RUN[k] / "scores.json").read_text(encoding="utf-8")) for k in ARMS}
_files = [set(r["file"] for r in DATA[k]) for k in ARMS]
assert _files[0] == _files[1], "the two runs must cover the same letters"


def subset(arm: str, which: str) -> list[dict]:
    rows = DATA[arm]
    if which == "test":
        return [r for r in rows if r["seed"] in TEST_SEEDS]
    if which == "dev":
        return [r for r in rows if r["seed"] not in TEST_SEEDS]
    return rows


def outcomes(arm: str, setup: str = "dual", which: str = "all") -> Counter:
    return Counter(r[setup]["outcome"] for r in subset(arm, which))


def ran(arm: str) -> list[dict]:
    """Letters that reached the models (one test letter stops at redaction in both runs)."""
    return [r for r in DATA[arm] if r["est_api_cost_usd"] > 0 and "REDACTION_CHECK_FAILED" not in r["dual"]["reason_codes"]]


def cost_per_letter(arm: str) -> float:
    return statistics.mean(r["est_api_cost_usd"] for r in ran(arm))


def time_per_letter(arm: str) -> float:
    return statistics.mean(r["duration_s"] for r in ran(arm))


def failures(arm: str) -> int:
    """Model calls that failed (letters stopped by the local redaction check are not counted)."""
    return sum(1 for r in DATA[arm] if "READER_FAILED" in r["dual"]["reason_codes"])


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.png", dpi=mf.DPI)
    fig.savefig(OUT / f"{name}.svg")
    plt.close(fig)
    print("wrote", name)


def setup_name(arm: str, setup: str) -> str:
    _, label, a, b, _ = ARMS[arm]
    return {"dual": f"{label} (dual)", "single_A": f"{a} alone", "single_B": f"{b} alone"}[setup]


# ---------------------------------------------------------------- 1. scorecard tiles
def fig_scorecard() -> None:
    fig = new_fig("Two model pairs, same 56 letters",
                  "Dual reader + rule checks. Each column is one pair; each row one measure.")
    measures = [
        ("Silent errors", lambda k: f"{outcomes(k)['silent_error']}", "wrong value, auto-passed, nobody looks"),
        ("Letters fully correct", lambda k: f"{100 * sum(not r['dual']['wrong_fields'] for r in DATA[k]) / len(DATA[k]):.0f}%",
         "all six fields match the label"),
        ("Auto-passed", lambda k: f"{100 * (outcomes(k)['auto_ok'] + outcomes(k)['silent_error']) / len(DATA[k]):.0f}%",
         "no person needed"),
        ("False alarms", lambda k: f"{outcomes(k)['false_alarm']}", "correct, but sent to a person"),
        ("Cost per letter", lambda k: f"${cost_per_letter(k):.3f}", "measured tokens x list price"),
        ("Time per letter", lambda k: f"{time_per_letter(k):.0f} s", "both readers in parallel"),
    ]
    x_label, xs = 0.04, [0.42, 0.71]
    top, row_h = 0.74, 0.105
    for j, k in enumerate(ARMS):
        fig.text(xs[j], top + 0.05, ARMS[k][1], fontsize=15, fontweight="semibold", color=INK, va="center")
        fig.patches.append(Rectangle((xs[j] - 0.012, top + 0.035), 0.006, 0.03, transform=fig.transFigure,
                                     facecolor=ARMS[k][4], edgecolor="none"))
    for i, (name, fn, note) in enumerate(measures):
        y = top - i * row_h
        fig.add_artist(plt.Line2D([x_label, 0.96], [y - 0.072] * 2, color=mf.GRID, linewidth=1,
                                  transform=fig.transFigure))
        fig.text(x_label, y - 0.012, name, fontsize=15, color=INK, va="center")
        fig.text(x_label, y - 0.045, note, fontsize=11, color=INK2, va="center")
        for j, k in enumerate(ARMS):
            fig.text(xs[j], y - 0.025, fn(k), fontsize=24, fontweight="semibold", color=INK, va="center")
    footnote(fig, f"Runs {RUN['opus_sonnet'].name} and {RUN['sonnet_haiku'].name}. Claude API reader, "
                  "effort high, same prompts and rules. 24 dev + 32 test letters.")
    save(fig, "cmp_01_scorecard")


# ---------------------------------------------------------------- 2. outcome mix per set-up
def fig_mix(which: str = "all") -> None:
    n = len(subset("opus_sonnet", which))
    fig = new_fig("Where each letter ended up",
                  f"Share of the {n} letters by outcome, for each pair and for each of its readers alone")
    rows = [(k, s) for k in ARMS for s in ("dual", "single_A", "single_B")]
    ax = fig.add_axes([0.30, 0.12, 0.60, 0.60])
    ax.set_xlim(0, 1.05)
    ax.set_ylim(len(rows) + 0.2, -0.6)
    ax.axis("off")
    gap = 0.003
    for i, (k, s) in enumerate(rows):
        yy = i + (0.6 if i >= 3 else 0)
        c = outcomes(k, s, which)
        x = 0.0
        for o in OUTCOMES:
            v = c[o]
            if not v:
                continue
            w = v / n
            ax.add_patch(Rectangle((x + gap, yy - 0.32), w - 2 * gap, 0.64, facecolor=OUT_COLOR[o], edgecolor="none"))
            if w > 0.025:
                ax.text(x + w / 2, yy, str(v), ha="center", va="center", fontsize=12.5, color=OUT_TEXT[o],
                        fontweight="semibold")
            else:                                   # too thin to hold its number: label just past the bar
                ax.text(1.008, yy, f"{v} {OUT_LABEL[o].lower()}", ha="left", va="center", fontsize=11.5,
                        color=INK, fontweight="semibold")
            x += w
        fx, fy = fig.transFigure.inverted().transform(ax.transData.transform((0, yy)))
        fig.text(0.285, fy, setup_name(k, s), ha="right", va="center", fontsize=13,
                 fontweight="semibold" if s == "dual" else "normal")
    legend_row(fig, [(OUT_LABEL[o], OUT_COLOR[o]) for o in OUTCOMES], y=0.80, x=0.04)
    footnote(fig, "Letter counts. 'Alone' = the rules applied to one reader's reading from the same run (no extra calls).\n"
                  "Silent error is the only outcome where a wrong value is emailed without a person checking it.")
    save(fig, f"cmp_02_outcome_mix{'' if which == 'all' else '_' + which}")


# ---------------------------------------------------------------- 3. silent errors / false alarms, dev vs test
def fig_risk() -> None:
    fig = new_fig("Safety and workload, dev vs test",
                  "Left: silent errors (lower is safer). Right: false alarms (lower means less needless review).")
    for p, (o, title) in enumerate([("silent_error", "Silent errors"), ("false_alarm", "False alarms")]):
        ax = fig.add_axes([0.08 + p * 0.47, 0.17, 0.40, 0.52])
        ax.set_title(title, fontsize=15, pad=10)
        groups = ["dev", "test"]
        ymax = max(4, max(outcomes(k, "dual", g)[o] for k in ARMS for g in groups) + 1)
        ax.set_xlim(-0.6, 1.6)
        ax.set_ylim(0, ymax)
        recessive(ax, "y")
        ax.spines["left"].set_visible(False)
        ax.set_yticks(range(0, ymax + 1))
        ax.set_xticks([0, 1], [f"Dev ({len(subset('opus_sonnet', 'dev'))})", f"Test ({len(subset('opus_sonnet', 'test'))})"],
                      fontsize=13.5, color=INK)
        bw = 0.32
        for i, g in enumerate(groups):
            for j, k in enumerate(ARMS):
                v = outcomes(k, "dual", g)[o]
                x = i + (j - 0.5) * (bw + 0.03)
                if v:
                    bar(ax, x - bw / 2, 0, x + bw / 2, v, ARMS[k][4], "top")
                ax.text(x, v + ymax * 0.02, str(v), ha="center", va="bottom", fontsize=13, color=INK,
                        fontweight="semibold" if v else "normal")
        if p == 0:
            ax.set_ylabel("letters")
    legend_row(fig, [(ARMS[k][1], ARMS[k][4]) for k in ARMS], y=0.80)
    footnote(fig, "Dual set-up (both readers + rules). Prompts were tuned on the dev letters with the earlier "
                  "Opus 5 + Sonnet 4.5 pair; neither pair here was tuned for.")
    save(fig, "cmp_03_silent_and_false_alarms")


# ---------------------------------------------------------------- 4. field accuracy
def fig_fields() -> None:
    fig = new_fig("Accuracy per field",
                  "Share of the 56 letters where the emailed value matches the label (dual set-up)")
    ax = fig.add_axes([0.24, 0.14, 0.70, 0.58])
    acc = {k: {f: sum(r["dual"]["correct"][f] for r in DATA[k]) / len(DATA[k]) for f in FIELDS} for k in ARMS}
    lo = min(0.6, min(v for a in acc.values() for v in a.values()) - 0.05)
    ax.set_xlim(lo, 1.03)
    ax.set_ylim(len(FIELDS) - 0.5, -0.5)
    recessive(ax, "x")
    ax.spines["left"].set_visible(False)
    ax.set_yticks(range(len(FIELDS)), [FIELD_LABEL[f] for f in FIELDS], fontsize=13.5, color=INK)
    ticks = [t / 10 for t in range(int(lo * 10), 11)]
    ax.set_xticks(ticks, [f"{t:.0%}" for t in ticks])
    n = len(DATA["opus_sonnet"])
    for i, f in enumerate(FIELDS):
        a, b = acc["opus_sonnet"][f], acc["sonnet_haiku"][f]
        if abs(a - b) < 1e-9:                     # tie: both dots, stacked, one label
            for k, dy in [("opus_sonnet", -0.13), ("sonnet_haiku", 0.13)]:
                ax.scatter([a], [i + dy], s=110, color=ARMS[k][4], zorder=3, edgecolor=SURFACE, linewidth=2)
            ax.text(a - 0.008, i, f"both {round(a * n)}/{n}", fontsize=11, color=INK2, ha="right", va="center")
            continue
        ax.plot([a, b], [i, i], color=BASE, linewidth=2, zorder=1)
        for k, v, dy in [("opus_sonnet", a, -0.3), ("sonnet_haiku", b, 0.3)]:
            ax.scatter([v], [i], s=110, color=ARMS[k][4], zorder=3, edgecolor=SURFACE, linewidth=2)
            ax.text(v, i + dy, f"{round(v * n)}/{n}", fontsize=11, color=INK2, ha="center", va="center")
    legend_row(fig, [(ARMS[k][1], ARMS[k][4]) for k in ARMS], y=0.79, marker="o")
    footnote(fig, "Same letters, labels and scoring as the results report. Tribute text must match character for character.")
    save(fig, "cmp_04_field_accuracy")


# ---------------------------------------------------------------- 5. cost and time per letter
def fig_cost_time() -> None:
    fig = new_fig("Cost and time per letter", "Each dot is one letter. Two separate panels, one per measure.")
    hi_cost = max(r["est_api_cost_usd"] for k in ARMS for r in ran(k)) * 1.1
    hi_time = max(r["duration_s"] for k in ARMS for r in ran(k)) * 1.1
    specs = [("est_api_cost_usd", "Estimated API cost per letter (USD, list price)", hi_cost, lambda v: f"${v:.3f}"),
             ("duration_s", "Seconds per letter (end to end)", hi_time, lambda v: f"{v:.0f} s")]
    for p, (key, title, hi, fmt) in enumerate(specs):
        ax = fig.add_axes([0.20 + p * 0.41, 0.16, 0.35, 0.54])
        ax.set_title(title, fontsize=13.5, pad=10)
        ax.set_xlim(0, hi)
        ax.set_ylim(1.6, -0.6)
        recessive(ax, "x")
        ax.spines["left"].set_visible(False)
        ax.set_yticks([0, 1], [ARMS[k][1] for k in ARMS] if p == 0 else ["", ""], fontsize=13, color=INK)
        for i, k in enumerate(ARMS):
            vals = [r[key] for r in ran(k)]
            jitter = [((h * 0.6180339) % 1 - 0.5) * 0.36 for h in range(len(vals))]
            ax.scatter(vals, [i + j for j in jitter], s=40, color=ARMS[k][4], alpha=0.85, edgecolor=SURFACE,
                       linewidth=1)
            m = statistics.mean(vals)
            ax.plot([m, m], [i - 0.3, i + 0.3], color=INK, linewidth=2)
            ax.text(m, i - 0.36, f"mean {fmt(m)}", ha="center", va="bottom", fontsize=11, color=INK)
    footnote(fig, "Letters that stopped at the local redaction check (no model call) are left out. "
                  "Prices: Opus 5.5 \\$4/\\$20, Sonnet 5.5 \\$2/\\$10, Haiku 5.5 \\$0.10/\\$0.50 per million tokens in/out.")
    save(fig, "cmp_05_cost_time")


# ---------------------------------------------------------------- 6. monthly cost
def fig_monthly() -> None:
    fig = new_fig(f"What {LETTERS_PER_MONTH} letters a month would cost",
                  "Model cost only, at list prices, from the measured average per letter")
    ax = fig.add_axes([0.30, 0.20, 0.62, 0.48])
    vals = {k: cost_per_letter(k) * LETTERS_PER_MONTH for k in ARMS}
    hi = max(vals.values()) * 1.25
    ax.set_xlim(0, hi)
    ax.set_ylim(1.6, -0.6)
    recessive(ax, "x")
    ax.spines["left"].set_visible(False)
    ax.set_yticks([0, 1], [ARMS[k][1] for k in ARMS], fontsize=14, color=INK)
    ax.xaxis.set_major_formatter(lambda v, _: f"${v:,.0f}")
    for i, k in enumerate(ARMS):
        bar(ax, 0, i - 0.28, vals[k], i + 0.28, ARMS[k][4], "right")
        ax.text(vals[k] + hi * 0.015, i, f"${vals[k]:,.0f} / month", va="center", fontsize=14, fontweight="semibold")
    footnote(fig, "Excludes staff time for letters sent to review. Claude API list prices (config/settings.yaml).")
    save(fig, "cmp_06_monthly_cost")


# ---------------------------------------------------------------- report
def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}% ({n}/{d})" if d else "—"


def report() -> str:
    L = ["# Model comparison: Opus 5.5 + Sonnet 5.5 vs Sonnet 5.5 + Haiku 5.5", "",
         f"- Runs: `{RUN['opus_sonnet'].name}` and `{RUN['sonnet_haiku'].name}`",
         "- Same 56 letters (24 dev + 32 test, seeds and blurred/rotated variants), same prompts, rules and labels.",
         "- Claude API reader, effort high; dates checked as of 2026-12-09.",
         "- Prompts were tuned on the dev letters with the earlier Opus 5 + Sonnet 4.5 pair; neither pair here "
         "was tuned for, so the test-set rows are the honest ones.", "",
         "## Findings", "",
         "1. **Safety.** Opus 5.5 + Sonnet 5.5 had no silent errors on any of the 56 letters. Sonnet 5.5 + Haiku 5.5 "
         "had one (S12 v3): the donor wrote \"In loving *memery*\", and **both** readers quietly corrected it to "
         "\"memory\". They agreed, so the rules had nothing to flag and the email would have changed the donor's words. "
         "Two readers only protect you when their mistakes differ; two models that make the same 'helpful' correction "
         "do not catch each other.",
         "2. **Reader A carries the safety.** Opus 5.5 alone: 0 silent errors. Sonnet 5.5 alone: 6 and 4 (in the two runs), "
         "Haiku 5.5 alone: 4. In the cheaper pair the cross-check brought 4 down to 1, but not to 0.",
         "3. **Much of what Opus 'gets wrong' is caution.** On S04 and S09 Opus wrote `[?]` for one unsure character "
         "(\"Car[?]os\", \"Rus[?]o\") instead of guessing. That counts as a wrong field and the letter goes to a "
         "person (\"error caught\"); the cheaper pair guessed right and auto-passed it.",
         "4. **Workload.** The cheaper pair auto-passes more letters (39% vs 29%) and raises fewer false alarms (7 vs 10).",
         "5. **Cost and time.** $0.049 vs $0.143 per letter (about two-thirds less): $24 vs $72 for 500 letters a month. "
         "Time is about the same (46 s vs 49 s), because both readers run in parallel and the slower reader sets the pace.",
         "6. **Same model, different runs.** Sonnet 5.5 ran in both pairs and gave 6 silent errors on its own in one run "
         "and 4 in the other. Model output varies from run to run, and with 56 letters a difference of one or two letters "
         "is within that noise.",
         "7. **Versus the results report** (Opus 5 + Sonnet 4.5, test set): 0 silent errors, 12 caught, 7 auto-passed. "
         "Opus 5.5 + Sonnet 5.5 on the same 32 test letters: 0 silent errors, 11 caught, 10 auto-passed.",
         "",
         "**Recommendation:** keep Opus 5.5 + Sonnet 5.5. The saving from the cheaper pair (about $48 a month at 500 "
         "letters) is small next to the cost of emailing one altered tribute text to a donor's family. The cheaper pair "
         "could be revisited with a rule that flags corrected spellings, then re-tested.",
         "",
         "## Summary", "",
         "| Set-up | Letters | Fully correct | Silent errors | Errors caught | Expected reviews | False alarms | Auto-passed |",
         "|---|---|---|---|---|---|---|---|"]
    for which in ("all", "test", "dev"):
        for k in ARMS:
            for s in ("dual", "single_A", "single_B"):
                rows = subset(k, which)
                oc = Counter(r[s]["outcome"] for r in rows)
                fully = sum(1 for r in rows if not r[s]["wrong_fields"])
                name = setup_name(k, s)
                L.append(f"| {'**' + name + '**' if s == 'dual' else name} — {which} | {len(rows)} | {pct(fully, len(rows))} "
                         f"| **{oc['silent_error']}** | {oc['caught']} | {oc['expected_review']} | {oc['false_alarm']} "
                         f"| {pct(oc['auto_ok'] + oc['silent_error'], len(rows))} |")
    L += ["", "## Field accuracy (dual, all 56 letters)", "", "| Field | " + " | ".join(ARMS[k][1] for k in ARMS) + " |",
          "|---|---|---|"]
    for f in FIELDS:
        L.append(f"| {FIELD_LABEL[f]} | " + " | ".join(pct(sum(r['dual']['correct'][f] for r in DATA[k]), len(DATA[k]))
                                                    for k in ARMS) + " |")
    L += ["", "## Cost and time (letters that reached the models)", "",
          "| Pair | Cost per letter | Per 500 letters | Time per letter | Tokens in / out per letter | Failed model calls |",
          "|---|---|---|---|---|---|"]
    for k in ARMS:
        rs = ran(k)
        tin = statistics.mean(r["usage"]["input_tokens"] for r in rs)
        tout = statistics.mean(r["usage"]["output_tokens"] for r in rs)
        L.append(f"| {ARMS[k][1]} | ${cost_per_letter(k):.3f} | ${cost_per_letter(k) * 500:,.0f} | "
                 f"{time_per_letter(k):.0f} s | {tin:,.0f} / {tout:,.0f} | {failures(k)} |")
    L += ["", "## Letters where the two pairs ended differently", "",
          "| Letter | Set | " + " | ".join(ARMS[k][1] for k in ARMS) + " |", "|---|---|---|---|"]
    by = {k: {r["file"]: r for r in DATA[k]} for k in ARMS}
    for f in sorted(by["opus_sonnet"]):
        a, b = by["opus_sonnet"][f], by["sonnet_haiku"][f]
        if a["dual"]["outcome"] != b["dual"]["outcome"]:
            def cell(r):
                x = r["dual"]
                extra = f"; wrong: {', '.join(x['wrong_fields'])}" if x["wrong_fields"] else ""
                return f"{x['outcome']}{extra} ({', '.join(x['reason_codes']) or '—'})"
            L.append(f"| {f} | {'test' if a['seed'] in TEST_SEEDS else 'dev'} | {cell(a)} | {cell(b)} |")
    L += ["", "## Silent errors in detail", ""]
    for k in ARMS:
        bad = [r for r in DATA[k] if r["dual"]["outcome"] == "silent_error"]
        L.append(f"**{ARMS[k][1]}:** {len(bad)}")
        for r in bad:
            for f in r["dual"]["wrong_fields"]:
                L.append(f"- {r['file']} — {f}: got `{json.dumps(r['got'].get(f), ensure_ascii=False)}`, "
                         f"expected `{json.dumps(r['expected'].get(f), ensure_ascii=False)}`")
        L.append("")
    L += ["## Figures", ""] + [f"- `figures/compare/{p.stem}.png`" for p in sorted(OUT.glob("*.png"))]
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    fig_scorecard()
    fig_mix("all")
    fig_mix("test")
    fig_risk()
    fig_fields()
    fig_cost_time()
    fig_monthly()
    REPORT.write_text(report(), encoding="utf-8")
    print("wrote", REPORT.relative_to(ROOT))
