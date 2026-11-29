"""A second install on one machine must never read or overwrite the owner's Gmail.

gmail/gmail_api.py was hardcoded to ~/.gmail-mcp, the folder the gmail MCP server uses
for the MACHINE OWNER's own mailbox. Running a job search for another person on the
same machine would have read the owner's inbox, and authorizing that person would have
overwritten the owner's token.
"""
from __future__ import annotations

import importlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "gmail"))


def _reload(monkeypatch, env=None):
    if env is None:
        monkeypatch.delenv("GMAIL_DIR", raising=False)
    else:
        monkeypatch.setenv("GMAIL_DIR", env)
    import gmail_api
    return importlib.reload(gmail_api)


def test_env_wins(monkeypatch, tmp_path):
    g = _reload(monkeypatch, str(tmp_path))
    assert g.GMAIL_DIR == str(tmp_path)


def test_an_install_with_its_own_folder_is_isolated(monkeypatch, tmp_path):
    # the folder's existence is the opt-in, even before a token is in it
    import gmail_api
    monkeypatch.delenv("GMAIL_DIR", raising=False)
    fake = tmp_path / "gmail" / "gmail_api.py"
    fake.parent.mkdir()
    fake.write_text("")
    (tmp_path / "store" / "gmail").mkdir(parents=True)
    monkeypatch.setattr(gmail_api, "__file__", str(fake))
    assert gmail_api._gmail_dir() == str(tmp_path / "store" / "gmail")


def test_without_a_folder_the_old_default_is_unchanged(monkeypatch, tmp_path):
    import gmail_api
    monkeypatch.delenv("GMAIL_DIR", raising=False)
    fake = tmp_path / "gmail" / "gmail_api.py"
    fake.parent.mkdir()
    fake.write_text("")
    monkeypatch.setattr(gmail_api, "__file__", str(fake))
    assert gmail_api._gmail_dir() == os.path.expanduser("~/.gmail-mcp")


def test_auth_helper_refuses_the_owners_folder():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "gmail_auth.py")],
                       env={**os.environ, "GMAIL_DIR": os.path.expanduser("~/.gmail-mcp")},
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 2
    assert "Refusing" in r.stdout


def test_auth_helper_is_read_only():
    src = (ROOT / "tools" / "gmail_auth.py").read_text()
    assert '"https://www.googleapis.com/auth/gmail.readonly"' in src
    for wide in ("gmail.modify", "gmail.send", "mail.google.com/"):
        assert wide not in src.split("SCOPES", 1)[1].split("\n", 1)[0], wide
