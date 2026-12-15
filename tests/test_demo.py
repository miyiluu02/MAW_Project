"""demo.py: which files it accepts, and that nothing is sent without a yes. No model calls, no email."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("demo", ROOT / "demo.py")
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


def test_accepts_letters_from_the_demo_folders():
    files = demo.check_demo_files([str(ROOT / "samples" / "Donation-scan.pdf"),
                                   str(ROOT / "evals" / "data" / "seeds" / "S12.pdf")])
    assert [f.name for f in files] == ["Donation-scan.pdf", "S12.pdf"]


@pytest.mark.parametrize("path", ["README.md", "config/settings.yaml", "docs/results/figures/01_headline_tiles.png"])
def test_refuses_anything_else(path):
    with pytest.raises(demo.DemoError):
        demo.check_demo_files([str(ROOT / path)])


def test_refuses_missing_file_and_empty_list():
    with pytest.raises(demo.DemoError, match="Not found"):
        demo.check_demo_files([str(ROOT / "samples" / "nope.pdf")])
    with pytest.raises(demo.DemoError):
        demo.check_demo_files([])


def test_list_shows_the_test_letters(capsys):
    assert demo.main(["--list"]) == 0
    out = capsys.readouterr().out
    assert "samples/Donation-scan.pdf" in out and "evals/data/seeds/S12.pdf" in out


def test_send_needs_a_yes():
    assert demo.confirm(["a@b.org"], 2, ask=lambda _: "y") is True
    assert demo.confirm(["a@b.org"], 2, ask=lambda _: "") is False
    assert demo.confirm(["a@b.org"], 2, ask=lambda _: "no") is False


def test_send_to_me_with_empty_dev_list_stops_before_signing_in(monkeypatch, capsys):
    def no_sign_in(gc):
        raise AssertionError("must not sign in")
    monkeypatch.setattr(demo.m365, "get_target", no_sign_in)
    rc = demo.main([str(ROOT / "samples" / "Donation-scan.pdf"), "--send", "--to-me"])
    assert rc == 2 and "config/recipients.yaml" in capsys.readouterr().out


def test_check_runs_without_calls_and_flags_missing_claude(monkeypatch, capsys, cfg):
    import shutil
    monkeypatch.setattr(shutil, "which", lambda name: None)       # pretend Claude Code is not installed
    for v in ("M365_TENANT_ID", "M365_CLIENT_ID"):
        monkeypatch.delenv(v, raising=False)
    assert demo.check_setup(cfg) is False
    out = capsys.readouterr().out
    assert "Claude Code installed" in out and "FIX" in out and "M365_CLIENT_ID" in out
