"""Process scanned donation letters.

    python run.py samples/                      # every PDF/image in a folder
    python run.py samples/Donation-scan.pdf     # one letter
    python run.py samples/ --profile demo --send   # really send, to the 'demo' recipient list

By default emails are written to outbox/ (dry run). --send really sends, through Microsoft 365
(Microsoft Graph) unless email.send_via in config/settings.yaml says smtp.
"""
from __future__ import annotations

import argparse
from datetime import date
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from donation_intake.audit import AuditLog            # noqa: E402
from donation_intake.backends import BackendError     # noqa: E402
from donation_intake.config import load_config        # noqa: E402
from donation_intake.pipeline import PrivacyGuardError, process_letter  # noqa: E402
from donation_intake.preprocess import IMAGE_SUFFIXES  # noqa: E402


def collect(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in IMAGE_SUFFIXES | {".pdf"})
        elif p.exists():
            files.append(p)
        else:
            sys.exit(f"Not found: {p}")
    return files


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="PDF/image files or folders")
    ap.add_argument("--profile", help="recipient list from config/recipients.yaml (default: settings)")
    ap.add_argument("--send", action="store_true", help="really send (email.send_via: graph = Microsoft 365, or smtp) instead of writing to outbox/")
    ap.add_argument("--backend", choices=["claude_code", "anthropic_api", "replay"], help="override settings")
    ap.add_argument("--no-email", action="store_true", help="skip the email step")
    ap.add_argument("--received", type=date.fromisoformat, metavar="YYYY-MM-DD",
                    help="date the letters arrived (default: today; a 'Received' stamp on the letter wins)")
    args = ap.parse_args()

    overrides = {}
    if args.backend:
        overrides["backend"] = args.backend
    cfg = load_config(overrides=overrides)
    if args.send:
        cfg.settings["email"]["mode"] = cfg.settings["email"].get("send_via", "graph")
    audit = AuditLog(cfg.path(cfg.settings["paths"]["audit_db"]))

    files = collect(args.paths)
    print(f"{len(files)} letter(s); backend={cfg.backend_name}; email={cfg.settings['email']['mode']}"
          f" → profile '{args.profile or cfg.settings['email']['profile']}'\n")
    summary = []
    for f in files:
        try:
            r = process_letter(cfg, f, audit=audit, send=not args.no_email, profile=args.profile, today=args.received)
            summary.append((f.name, r.decision.status, len(r.decision.reasons), r.est_api_cost_usd))
        except (PrivacyGuardError, BackendError) as e:
            print(f"!! {f.name}: {e}")
            summary.append((f.name, "ERROR", 0, 0.0))
        print()
    print("Summary:")
    for name, status, n, cost in summary:
        print(f"  {status:13s} {name}  ({n} reason(s), est. API ${cost:.3f})")
    return 0 if all(s != "ERROR" for _, s, _, _ in summary) else 1


if __name__ == "__main__":
    sys.exit(main())
