"""Interview demo: process the given test letters and email the results.

    python demo.py --check                                        # is this computer ready? (no calls)
    python demo.py --list                                         # letters you can use
    python demo.py samples/Demo-pass-1.pdf evals/data/seeds/S12.pdf       # dry run: emails go to outbox/
    python demo.py --signin                                       # sign in to Microsoft 365 ahead of time
    python demo.py samples/Demo-pass-1.pdf --send --to-me        # really send, to yourself (dev list)
    python demo.py samples/Demo-pass-1.pdf evals/data/seeds/S03.pdf --send    # really send, to the demo list

Only made-up test letters are accepted (samples/, evals/data/seeds/, evals/data/variants/).
Email goes through Microsoft 365 (Microsoft Graph) with the device-code sign-in: you sign in once in a
browser and the emails are sent from your own mailbox. Before anything is sent the recipients are shown
and you are asked to confirm (skip with --yes). Setup: README -> "Demo".
"""
from __future__ import annotations

import argparse
from datetime import date
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from donation_intake import m365                          # noqa: E402
from donation_intake.audit import AuditLog                # noqa: E402
from donation_intake.backends import BackendError         # noqa: E402
from donation_intake.config import load_config            # noqa: E402
from donation_intake.notify import RecipientError, check_recipients, subject_line  # noqa: E402
from donation_intake.pipeline import PrivacyGuardError, process_letter  # noqa: E402
from donation_intake.preprocess import IMAGE_SUFFIXES     # noqa: E402

DEMO_DIRS = ["samples", "evals/data/seeds", "evals/data/variants"]
SUFFIXES = IMAGE_SUFFIXES | {".pdf"}


class DemoError(Exception):
    pass


def demo_letters(root: Path = ROOT) -> dict[str, list[Path]]:
    out = {}
    for d in DEMO_DIRS:
        folder = root / d
        out[d] = sorted(f for f in folder.iterdir() if f.suffix.lower() in SUFFIXES) if folder.is_dir() else []
    return out


def check_demo_files(paths: list[str], root: Path = ROOT) -> list[Path]:
    """Every file must exist and sit directly in one of the demo folders (made-up test data only)."""
    if not paths:
        raise DemoError("Give at least one letter, e.g. python demo.py samples/Donation-scan.pdf "
                        "(python demo.py --list shows them all)")
    allowed = [(root / d).resolve() for d in DEMO_DIRS]
    files = []
    for raw in paths:
        p = Path(raw)
        p = (p if p.is_absolute() else Path.cwd() / p).resolve()
        if not p.is_file():
            raise DemoError(f"Not found: {raw}")
        if p.suffix.lower() not in SUFFIXES:
            raise DemoError(f"Not a PDF or image: {raw}")
        if p.parent not in allowed:
            raise DemoError(f"{raw} is not one of the test letters. The demo only takes files from: "
                            + ", ".join(d + "/" for d in DEMO_DIRS))
        files.append(p)
    return files


def confirm(recipients: list[str], n_letters: int, ask=input) -> bool:
    print(f"\nAbout to send {n_letters} email(s) to:")
    for r in recipients:
        print(f"    {r}")
    return ask("Send? [y/N] ").strip().lower() in ("y", "yes")


def check_setup(cfg) -> bool:
    """What the demo needs on this computer. No model call, no email; prints no secrets."""
    import importlib.util
    import os
    import platform
    import shutil
    import subprocess

    ok = True

    def line(good: bool | None, what: str, hint: str = "") -> None:
        nonlocal ok
        mark = {True: "ok  ", False: "FIX ", None: "note"}[good]
        ok = ok and good is not False
        print(f"  [{mark}] {what}" + (f"\n         -> {hint}" if hint and good is not True else ""))

    print(f"Computer: {platform.system()} {platform.machine()}, Python {platform.python_version()}")
    line(sys.version_info >= (3, 11), f"Python {platform.python_version()}",
         "use Python 3.14 (the versions in requirements.txt were tested with it)")
    missing = [m for m in ("cv2", "pymupdf", "rapidocr_onnxruntime", "msal", "requests", "yaml", "zipcodes")
               if importlib.util.find_spec(m) is None]
    line(not missing, "Python packages" + (f" missing: {', '.join(missing)}" if missing else ""),
         "pip install -r requirements.txt (inside the venv)")

    backend = cfg.backend_name
    if backend == "claude_code":
        exe = shutil.which("claude")
        line(bool(exe), "Claude Code installed" + (f" ({exe})" if exe else ""),
             "install Claude Code, then check: claude -p \"hi\"")
        if exe:
            ver = subprocess.run([exe, "--version"], capture_output=True, text=True).stdout.strip()
            st = {}
            try:
                from donation_intake.backends.claude_code import ClaudeCodeBackend
                st = ClaudeCodeBackend(profile="ambient").auth_status()
            except Exception as e:  # noqa: BLE001
                line(False, f"claude auth status failed: {e}")
            provider = st.get("apiProvider", "unknown")
            line(bool(st.get("loggedIn")), f"Claude Code {ver}, signed in: {bool(st.get('loggedIn'))}, "
                 f"provider: {provider}", "set up Claude Code (README -> Demo on a Mac)")
            line(None,
                 "The test results were measured with Claude Code 2.1.220 (Opus 5 + Sonnet 4.5). "
                 "Another provider or version may use other models; the email footer shows which.")
    else:
        line(bool(os.environ.get("ANTHROPIC_API_KEY")) or None, f"backend {backend}",
             "ant auth login (or set ANTHROPIC_API_KEY); this backend has not been run end to end yet")

    gc = cfg.settings["email"]["graph"]
    for key in ("tenant_id_env", "client_id_env"):
        line(bool(os.environ.get(gc[key])), f"{gc[key]} set", "README -> Demo, step 1c")
    cache = Path(os.path.expanduser(gc.get("token_cache", "~/.donation-intake/msal_cache.json")))
    line(cache.exists() or None, "Microsoft 365 sign-in cached", "python demo.py --signin")

    for prof in ("dev", "demo"):
        n = len(cfg.recipient_list(prof))
        line(n > 0 or (None if prof == "demo" else False), f"recipients '{prof}': {n}",
             "add your own address under dev: in config/recipients.yaml" if prof == "dev" else "")

    counts = {d: len(v) for d, v in demo_letters().items()}
    line(counts["samples"] > 0 and counts["evals/data/seeds"] > 0,
         f"test letters: samples {counts['samples']}, seeds {counts['evals/data/seeds']}, "
         f"variants {counts['evals/data/variants']}")
    if counts["evals/data/variants"] == 0:
        line(None, "variants are not in Git; to use them:",
             "python evals/degrade.py samples/*.pdf evals/data/seeds/")
    print("\nReady." if ok else "\nFix the items marked FIX, then run python demo.py --check again.")
    return ok


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("letters", nargs="*", help="test letters (PDF or image) from the demo folders")
    ap.add_argument("--send", "-send", action="store_true",
                    help="really send through Microsoft 365 (default: dry run, emails written to outbox/)")
    ap.add_argument("--to-me", action="store_true", help="send to the 'dev' list (yourself) instead of 'demo'")
    ap.add_argument("--profile", help="any recipient list from config/recipients.yaml (overrides --to-me)")
    ap.add_argument("--yes", "-y", action="store_true", help="do not ask before sending")
    ap.add_argument("--open", action="store_true", help="open each dry-run email in the browser afterwards")
    ap.add_argument("--received", type=date.fromisoformat, metavar="YYYY-MM-DD",
                    help="date the letters arrived (default: today; a 'Received' stamp on the letter wins)")
    ap.add_argument("--list", action="store_true", help="list the letters you can use and exit")
    ap.add_argument("--signin", action="store_true", help="sign in to Microsoft 365 now (no letters processed)")
    ap.add_argument("--check", action="store_true",
                    help="check this computer is ready for the demo (no model call, no email)")
    args = ap.parse_args(argv)

    if args.list:
        for d, files in demo_letters().items():
            print(f"{d}/  ({len(files)})")
            for f in files:
                print(f"    {d}/{f.name}")
        print("\nDev set (prompts tuned on these): samples/*, S01, S04, S08, S11 and their variants.\n"
              "Test set: S02, S03, S05, S06, S07, S09, S10, S12 and their variants.")
        return 0

    cfg = load_config()
    email = cfg.settings["email"]
    email["graph"]["auth"] = "device_code"            # the demo always sends as the signed-in person
    profile = args.profile or ("dev" if args.to_me else "demo")

    if args.check:
        return 0 if check_setup(cfg) else 1

    if args.signin:
        target = m365.get_target(email["graph"])
        print(f"Signed in to Microsoft 365 as {target.sender or '(unknown)'}; the sign-in is cached.")
        return 0

    try:
        files = check_demo_files(args.letters)
        recipients = cfg.recipient_list(profile)
        if args.send:
            recipients = check_recipients(recipients, cfg.all_allowed_recipients())
    except (DemoError, RecipientError, KeyError) as e:
        hint = (f"\nAdd your address under '{profile}:' in config/recipients.yaml."
                if isinstance(e, RecipientError) and not cfg.recipient_list(profile) else "")
        print(f"!! {e}{hint}")
        return 2

    if args.send:
        email["mode"] = "graph"
        target = m365.get_target(email["graph"])        # sign in first, not halfway through the run
        print(f"Microsoft 365: sending as {target.sender or '(signed-in user)'}")
        if not args.yes and not confirm(recipients, len(files)):
            print("Nothing sent.")
            return 1
    else:
        email["mode"] = "dry_run"

    audit = AuditLog(cfg.path(cfg.settings["paths"]["audit_db"]))
    print(f"\n{len(files)} letter(s) · backend {cfg.backend_name} · "
          f"{'SENDING via Microsoft 365' if args.send else 'dry run (outbox/)'} · list '{profile}'\n")
    rows, ok = [], True
    for f in files:
        try:
            r = process_letter(cfg, f, audit=audit, send=True, profile=profile, today=args.received)
            rows.append((f.name, r.decision.status, subject_line(cfg.candidate_name, r.decision, f.name),
                         r.email_file))
        except (PrivacyGuardError, BackendError, m365.GraphError) as e:
            print(f"!! {f.name}: {e}")
            rows.append((f.name, "ERROR", str(e), None))
            ok = False
        print()

    print("Summary:")
    for name, status, subject, eml in rows:
        print(f"  {status:13s} {name}\n                {subject}")
        if eml:
            html = eml.with_suffix(".html")
            print(f"                {html if html.exists() else eml}")
            if args.open and html.exists():
                webbrowser.open(html.as_uri())
    if args.send:
        print("\nSent from your mailbox; copies are in its Sent Items folder.")
    return 0 if ok else 1


def run(argv: list[str] | None = None) -> int:
    try:
        return main(argv)
    except m365.GraphError as e:
        print(f"!! Microsoft 365: {e}\n   Setup steps: README -> Demo.")
        return 2


if __name__ == "__main__":
    sys.exit(run())
