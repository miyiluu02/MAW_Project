"""Create draft labels from the seed content sheets (step 4.1 of the labelling process).

    python evals/make_labels.py          # writes evals/labels/S*.json that don't exist yet
    python evals/make_labels.py --force  # overwrite drafts (careful: loses manual corrections)

A draft is only the starting point. Person 1 then checks it word for word against the scan
(people slip when writing — the paper wins), person 2 reviews it independently, and both
names go into "labelled_by".
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    for p in sorted((ROOT / "evals" / "seed_specs").glob("S*.yaml")):
        spec = yaml.safe_load(p.read_text(encoding="utf-8"))
        out = ROOT / "evals" / "labels" / f"{spec['id']}.json"
        if out.exists() and not args.force:
            print(f"keep  {out.name} (exists)")
            continue
        label = {
            "id": spec["id"], "seed": spec["id"], "category": "hand-made seed", "split": spec.get("split"),
            "purpose": spec["purpose"],
            "labelled_by": ["draft from seed spec", "TODO: person 1 (checked against scan)", "TODO: person 2"],
            "expected": spec["label"],
            "expected_status": spec["expected_status"],
            "expected_reason_codes": spec.get("expected_reason_codes", []),
            "notes": spec.get("notes", ""),
        }
        out.write_text(json.dumps(label, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {out.name}")


if __name__ == "__main__":
    main()
