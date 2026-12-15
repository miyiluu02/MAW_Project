"""Run the test set and write evals/report.md.

    python evals/run_eval.py --set dev                 # run the pipeline on the dev set (model calls)
    python evals/run_eval.py --rescore evals/runs/<id>  # re-score a previous run with the current rules (no calls)
    python evals/run_eval.py --set all --models claude-sonnet-5-5 claude-haiku-5-5 --jobs 2 --tag sonnet-haiku
        # model comparison: Claude API reader with the given models for A and B

For each letter it records both readings, then scores three set-ups on the SAME readings:
  dual     – readings A + B + rule checks (the chosen design)
  single_A – reading A + rule checks only
  single_B – reading B + rule checks only
The comparison costs nothing extra because the single set-ups reuse the dual run's readings.
"""
from __future__ import annotations

import argparse
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from donation_intake import normalize as N                     # noqa: E402
from donation_intake.config import load_config, version_info   # noqa: E402
from donation_intake.pipeline import process_letter            # noqa: E402
from donation_intake.validate import AUTO_OK, FAILED, decide   # noqa: E402

LABELS = ROOT / "evals" / "labels"
RUNS = ROOT / "evals" / "runs"
FIELDS = ["donor_name", "address", "amount", "donation_date", "frequency", "tributes"]


# --- which files ---------------------------------------------------------------

def seed_file(seed: str) -> Path | None:
    for d in (ROOT / "samples", ROOT / "evals" / "data" / "seeds"):
        for ext in (".pdf", ".png", ".jpg", ".jpeg"):
            p = d / f"{seed}{ext}"
            if p.exists():
                return p
    return None


def files_for(set_name: str, include_variants: bool = True) -> list[tuple[Path, str, str]]:
    """[(file, seed, kind)] where kind is 'seed' or 'variant'."""
    split = yaml.safe_load((ROOT / "evals" / "split.yaml").read_text(encoding="utf-8")) or {}
    seeds = (split.get("dev") or []) + (split.get("test") or []) if set_name == "all" else (split.get(set_name) or [])
    out = []
    for s in seeds:
        f = seed_file(s)
        if f:
            out.append((f, s, "seed"))
        else:
            print(f"(skipping {s}: no file yet)")
        if include_variants:
            vdir = ROOT / "evals" / "data" / "variants"
            for v in sorted([*vdir.glob(f"{s}__v*.png"), *vdir.glob(f"{s}__v*.pdf")]):
                out.append((v, s, "variant"))
    return out


# --- scoring -----------------------------------------------------------------------

def field_correct(fname: str, got: dict[str, Any], exp: dict[str, Any]) -> bool:
    g, e = got.get(fname), exp.get(fname)
    if fname == "donation_date":
        # labels hold the date written on the check / letter (what the model reads); the date received
        # comes from a "Received" stamp or the processing date. Older records only have donation_date.
        g = got.get("written_date", g)
    if fname == "donor_name":
        return N.name(g) == N.name(e)
    if fname == "address":
        g = g or {}
        return all([N.street(g.get("street")) == N.street(e.get("street")),
                    N.city(g.get("city")) == N.city(e.get("city")),
                    N.state(g.get("state")) == N.state(e.get("state")),
                    N.zip5(g.get("zip")) == N.zip5(e.get("zip"))])
    if fname == "amount":
        return g is not None and abs(float(g) - float(e)) < 0.005
    if fname == "tributes":
        key = lambda t: (t["type"], N.verbatim(t.get("verbatim")))  # noqa: E731
        return sorted(map(key, g or [])) == sorted(map(key, e or []))
    return g == e


def tribute_exact(got: dict[str, Any], exp: dict[str, Any]) -> tuple[int, int]:
    """(# expected tribute mentions reproduced exactly, # expected)."""
    want = [N.verbatim(t["verbatim"]) for t in exp.get("tributes", [])]
    have = [N.verbatim(t.get("verbatim")) for t in got.get("tributes", [])]
    hit = 0
    for w in want:
        if w in have:
            have.remove(w)
            hit += 1
    return hit, len(want)


def score_one(decision, label: dict[str, Any]) -> dict[str, Any]:
    exp = label["expected"]
    rec = decision.record if decision.status != FAILED else {}
    correct = {f: (field_correct(f, rec, exp) if rec else False) for f in FIELDS}
    wrong = [f for f, ok in correct.items() if not ok]
    auto = decision.status == AUTO_OK
    flagged = decision.flagged_fields()
    if not wrong:
        if auto:
            outcome = "auto_ok"
        elif label.get("expected_status") == "NEEDS_REVIEW":
            outcome = "expected_review"     # the letter is designed to need a person
        else:
            outcome = "false_alarm"
    else:
        outcome = "silent_error" if auto else "caught"
    trib_hit, trib_n = tribute_exact(rec, exp) if rec else (0, len(exp.get("tributes", [])))
    codes = sorted({r.code for r in decision.reasons})
    return {
        "status": decision.status, "outcome": outcome, "correct": correct, "wrong_fields": wrong,
        "wrong_fields_flagged": [f for f in wrong if f in flagged],
        "tribute_exact": [trib_hit, trib_n],
        "reason_codes": codes,
        "expected_status_met": decision.status == label.get("expected_status"),
        "expected_reasons_met": set(label.get("expected_reason_codes", [])) <= set(codes),
        "reasons": [r.message for r in decision.reasons],
    }


def decisions_for(readings: dict[str, Any], errors: dict[str, str], rules: dict[str, Any], today: date):
    a, b = readings.get("a"), readings.get("b")
    return {
        "dual": decide({"a": a, "b": b}, rules, today=today, errors=errors),
        "single_A": decide({"a": a}, rules, today=today, errors=errors),
        "single_B": decide({"b": b}, rules, today=today, errors=errors),
    }


# --- report --------------------------------------------------------------------

def pct(n: int, d: int) -> str:
    return f"{100 * n / d:.0f}% ({n}/{d})" if d else "—"


def build_report(rows: list[dict[str, Any]], meta: dict[str, Any]) -> str:
    L = [f"# Test report — {meta['set']} set", "",
         f"- Run: `{meta['run_id']}` · {meta['letters']} letters from {meta['seeds']} seeds"
         f" · backend `{meta['backend']}` · version {meta['versions']['pipeline_version']}"
         f" · prompts `{meta['versions']['prompt_hash']}` · code `{meta['versions']['git_commit']}`",
         f"- Scored on: {meta['scored_at']}", ""]
    if meta.get("combined_from"):
        L[-1:] = ["- **Combined from runs:** " + "; ".join(f"{k}: `{v}`" for k, v in meta["combined_from"].items()), ""]
    if meta.get("only"):
        L[-1:] = [f"- **Partial run:** only {', '.join(meta['only'])}", ""]
    if meta["set"] == "dev":
        L += ["> ⚠ **Development set.** Prompts were tuned on these letters, so these numbers are optimistic. "
              "Only the test set gives honest numbers.", ""]

    configs = ["dual", "single_A", "single_B"]
    L += ["## Summary (the key number is silent errors: wrong but not sent to a person)", "",
          "| Set-up | Letters fully correct | Silent errors | Errors caught | Expected reviews | False alarms | Auto-passed |",
          "|---|---|---|---|---|---|---|"]
    for c in configs:
        rs = [r[c] for r in rows]
        n = len(rs)
        oc = Counter(r["outcome"] for r in rs)
        fully = sum(1 for r in rs if not r["wrong_fields"])
        L.append(f"| {c} | {pct(fully, n)} | **{oc['silent_error']}** | {oc['caught']} | {oc['expected_review']} | {oc['false_alarm']} "
                 f"| {pct(oc['auto_ok'] + oc['silent_error'], n)} |")
    L.append("")

    d = [r["dual"] for r in rows]
    oc = Counter(r["outcome"] for r in d)
    L += ["## Four outcomes (dual set-up)", "",
          "| | Not sent to a person | Sent to a person |", "|---|---|---|",
          f"| **Read correctly** | ✅ auto-passed: {oc['auto_ok']} | expected review: {oc['expected_review']} · false alarm: {oc['false_alarm']} |",
          f"| **Read wrong** | ❌ **silent error: {oc['silent_error']}** | ✅ caught: {oc['caught']} |", ""]

    L += ["## Field accuracy (dual set-up, values sent in the email)", "", "| Field | Seeds | Variants | All |",
          "|---|---|---|---|"]
    for f in FIELDS:
        cells = []
        for kind in ("seed", "variant", None):
            sub = [r for r in rows if kind is None or r["kind"] == kind]
            cells.append(pct(sum(r["dual"]["correct"][f] for r in sub), len(sub)))
        L.append(f"| {f} | {' | '.join(cells)} |")
    th = sum(r["dual"]["tribute_exact"][0] for r in rows)
    tn = sum(r["dual"]["tribute_exact"][1] for r in rows)
    L += ["", f"Tribute mentions reproduced exactly, character for character: **{pct(th, tn)}**", ""]

    exp_met = sum(r["dual"]["expected_status_met"] for r in rows)
    L += [f"Decision matched the label's expected status: {pct(exp_met, len(rows))}", ""]

    toks_in = sum(r["usage"]["input_tokens"] + r["usage"].get("cache_read_tokens", 0)
                  + r["usage"].get("cache_write_tokens", 0) for r in rows)
    toks_out = sum(r["usage"]["output_tokens"] for r in rows)
    cost = sum(r["est_api_cost_usd"] for r in rows)
    cli_cost = sum(r.get("cli_cost_usd", 0) for r in rows)
    used = sorted({m for r in rows for m in (r.get("models") or {}).values()})
    dur = [r["duration_s"] for r in rows if r["duration_s"]]
    L += ["## Cost and time (measured)", "",
          f"- Tokens: {toks_in:,} in (incl. cache) / {toks_out:,} out over {len(rows)} letters",
          f"- Estimated Anthropic API cost: **${cost / max(len(rows), 1):.3f} per letter** (${cost:.2f} total), "
          "from measured tokens × API list prices in config/settings.yaml",
          f"- Models actually used in this run: {', '.join(used) or '—'}; cost reported by Claude Code for them: "
          f"${cli_cost / max(len(rows), 1):.3f} per letter (${cli_cost:.2f} total)",
          f"- Time: {sum(dur) / max(len(dur), 1):.0f}s per letter on average (both readings run in parallel)", ""]

    L += ["## Per letter (dual set-up)", "",
          "| Letter | Kind | Status | Outcome | Wrong fields | Reasons |", "|---|---|---|---|---|---|"]
    for r in rows:
        x = r["dual"]
        L.append(f"| {r['file']} | {r['kind']} | {x['status']} | {x['outcome']} | {', '.join(x['wrong_fields']) or '—'} "
                 f"| {', '.join(x['reason_codes']) or '—'} |")
    L.append("")

    bad = [r for r in rows if r["dual"]["wrong_fields"]]
    if bad:
        L += ["## Details of letters with a wrong field", ""]
        for r in bad:
            L.append(f"### {r['file']} — {r['dual']['outcome']}")
            for f in r["dual"]["wrong_fields"]:
                L.append(f"- **{f}**: got `{json.dumps(r['got'].get(f), ensure_ascii=False)}`, "
                         f"expected `{json.dumps(r['expected'].get(f), ensure_ascii=False)}`")
            for m in r["dual"]["reasons"]:
                L.append(f"  - flag: {m}")
            L.append("")
    return "\n".join(L) + "\n"


# --- main ----------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--rescore", type=Path, help="re-score a previous run folder (no model calls)")
    ap.add_argument("--no-variants", action="store_true")
    ap.add_argument("--today", help="date used for date checks (default: run date)")
    ap.add_argument("--only", nargs="+", metavar="SEED", help="run only these seeds (and their variants)")
    ap.add_argument("--models", nargs=2, metavar=("A", "B"), help="Claude API models for readers A and B")
    ap.add_argument("--jobs", type=int, default=1, help="letters processed at the same time")
    ap.add_argument("--tag", default="", help="added to the run folder name")
    args = ap.parse_args()

    overrides = {}
    if args.models:
        overrides = {"backend": "anthropic_api", "extractors.a.model_api": args.models[0],
                     "extractors.b.model_api": args.models[1]}
    cfg = load_config(overrides=overrides)
    today = date.fromisoformat(args.today) if args.today else date.today()

    if args.rescore:
        run_dir = args.rescore
        meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
        today = date.fromisoformat(args.today or meta.get("today", str(today)))
    else:
        run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + f"-{args.set}" + (f"-{args.tag}" if args.tag else "")
        run_dir = RUNS / run_id
        run_dir.mkdir(parents=True)
        # a work folder per run, so two runs at the same time never share page images
        cfg.settings["paths"]["work_dir"] = str(Path(cfg.settings["paths"]["work_dir"]) / run_id)
        items = files_for(args.set, include_variants=not args.no_variants)
        if args.only:
            items = [it for it in items if it[1] in args.only]
        meta = {"run_id": run_id, "set": args.set, "only": args.only, "backend": cfg.backend_name,
                "models_requested": {k: (ex["model_api"] if cfg.backend_name == "anthropic_api"
                                         else ex["model_claude_code"])
                                     for k, ex in cfg.settings["extractors"].items()},
                "via": cfg.backend_name,
                "versions": version_info(cfg), "today": str(today), "items": [stem for stem in
                                                                               (f.stem for f, _, _ in items)]}

        def one(item):
            f, seed, kind = item
            tag = f.stem
            log = (lambda m: print("  " + m)) if args.jobs == 1 else (lambda m: print(f"  [{tag}] {m}"))
            print(f"\n=== {f.name} ({kind} of {seed})")
            try:
                res = process_letter(cfg, f, send=False, today=today, log=log)
                errors = {r.code: r.message for r in res.decision.reasons if r.code == "READER_FAILED"}
                rec = {"file": f.name, "seed": seed, "kind": kind, "readings": res.raw_readings,
                       "errors": errors, "models": res.models, "usage": res.usage.__dict__,
                       "est_api_cost_usd": res.est_api_cost_usd, "cli_cost_usd": res.cli_cost_usd,
                       "duration_s": res.duration_s,
                       "redaction_failed": any(r.code == "REDACTION_CHECK_FAILED" for r in res.decision.reasons)}
            except Exception as e:  # keep going; record the failure
                print(f"  !! {e}")
                rec = {"file": f.name, "seed": seed, "kind": kind, "readings": {}, "errors": {"run": str(e)},
                       "models": {}, "usage": {"input_tokens": 0, "output_tokens": 0}, "est_api_cost_usd": 0,
                       "duration_s": 0, "redaction_failed": False}
            (run_dir / f"{f.stem}.json").write_text(json.dumps(rec, indent=2, ensure_ascii=False), encoding="utf-8")

        with ThreadPoolExecutor(max_workers=max(args.jobs, 1)) as pool:
            list(pool.map(one, items))
        (run_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    rows = []
    for stem in meta["items"]:
        rec = json.loads((run_dir / f"{stem}.json").read_text(encoding="utf-8"))
        label = json.loads((LABELS / f"{rec['seed']}.json").read_text(encoding="utf-8"))
        readings = rec["readings"]
        errs = {k: v for k, v in rec.get("errors", {}).items()}
        decs = decisions_for({"a": readings.get("a"), "b": readings.get("b")},
                             {"a": errs.get("a", "failed"), "b": errs.get("b", "failed")}, cfg.rules, today)
        if rec.get("redaction_failed"):
            from donation_intake.validate import Decision, Reason
            failed = Decision(FAILED, [Reason("REDACTION_CHECK_FAILED", "privacy", "redaction check failed")])
            decs = {k: failed for k in decs}
        row = {"file": rec["file"], "seed": rec["seed"], "kind": rec["kind"], "usage": rec["usage"],
               "est_api_cost_usd": rec["est_api_cost_usd"], "cli_cost_usd": rec.get("cli_cost_usd", 0),
               "duration_s": rec["duration_s"], "models": rec.get("models", {}),
               "expected": label["expected"], "got": decs["dual"].record}
        for k, dcs in decs.items():
            row[k] = score_one(dcs, label)
        rows.append(row)

    meta["seeds"] = len({r["seed"] for r in rows})
    meta["letters"] = len(rows)
    meta["scored_at"] = datetime.now().isoformat(timespec="seconds")
    meta["versions"] = meta.get("versions") or version_info(cfg)
    report = build_report(rows, meta)
    (run_dir / "report.md").write_text(report, encoding="utf-8")
    (run_dir / "scores.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    (ROOT / "evals" / "report.md").write_text(report, encoding="utf-8")
    print(f"\nReport: evals/report.md (run folder {run_dir})")


if __name__ == "__main__":
    main()
