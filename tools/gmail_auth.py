#!/usr/bin/env python3
"""Authorize Gmail for THIS install, without touching anyone else's credentials.

    GMAIL_DIR=store/gmail .venv/bin/python tools/gmail_auth.py

The person whose mailbox it is runs this and approves in their OWN browser. Nothing
here sees, stores or types a password: Google issues a token after they consent, and
they can revoke it at any time from myaccount.google.com/permissions.

WHY A SEPARATE DIRECTORY. gmail/gmail_api.py used to read ~/.gmail-mcp, which is where
the gmail MCP server keeps the MACHINE OWNER's token. Running a second install for
another person on the same machine would have overwritten that token and broken the
owner's own Gmail. This refuses to write into ~/.gmail-mcp for that reason.

SCOPE IS READ-ONLY. The job agents read confirmation mail (job_verify) and fresh
verification codes (apply_otp). Neither sends, deletes or labels anything, so the token
can't either.

Needs one file first, from Google Cloud Console: an OAuth client of type "Desktop app"
for a project with the Gmail API enabled, downloaded and saved as
    $GMAIL_DIR/gcp-oauth.keys.json
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]


def main() -> int:
    raw = os.environ.get("GMAIL_DIR")
    if not raw:
        print("Set GMAIL_DIR to this install's own credential folder, e.g.\n"
              "  GMAIL_DIR=store/gmail .venv/bin/python tools/gmail_auth.py")
        return 2
    d = Path(raw).expanduser().resolve()
    if d == Path("~/.gmail-mcp").expanduser().resolve():
        print("Refusing: ~/.gmail-mcp holds this machine owner's own Gmail token, and "
              "writing here would overwrite it. Use a folder inside this install.")
        return 2
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)

    keys = d / "gcp-oauth.keys.json"
    if not keys.is_file():
        print(f"Missing {keys}\n"
              "Google Cloud Console -> APIs & Services -> Credentials -> Create OAuth "
              "client ID -> Desktop app -> Download JSON, and save it at that path.")
        return 1

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("Missing google-auth-oauthlib: .venv/bin/pip install google-auth-oauthlib")
        return 1

    flow = InstalledAppFlow.from_client_secrets_file(str(keys), SCOPES)
    # opens the owner's browser; they sign in and approve there, never here
    creds = flow.run_local_server(port=0, prompt="consent",
                                  authorization_prompt_message="Opening your browser to approve read-only Gmail access...")

    # gmail_api.py reads the gmail-mcp token shape: access_token, refresh_token,
    # expiry_date in ms epoch
    expiry_ms = int(creds.expiry.timestamp() * 1000) if creds.expiry else int((time.time() + 3000) * 1000)
    out = {"access_token": creds.token, "refresh_token": creds.refresh_token,
           "scope": " ".join(creds.scopes or SCOPES), "token_type": "Bearer",
           "expiry_date": expiry_ms}
    tok = d / "credentials.json"
    tok.write_text(json.dumps(out))
    os.chmod(tok, 0o600)

    # gmail_api.py's refresh reads client_id/secret/token_uri from an "installed" block
    k = json.loads(keys.read_text())
    if "installed" not in k and "web" in k:
        keys.write_text(json.dumps({"installed": k["web"]}))
    os.chmod(keys, 0o600)

    print(f"\nAuthorized, read-only. Token saved to {tok}")
    print("Revoke any time at https://myaccount.google.com/permissions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
