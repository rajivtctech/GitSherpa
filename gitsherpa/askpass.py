"""GUI credential prompt for git (SPEC O-5).

Git runs `$GIT_ASKPASS "<prompt>"` when it needs a username, password, token
or SSH passphrase that no credential helper supplied, and reads the answer
from stdout. GitSherpa points GIT_ASKPASS at a small wrapper script that runs
this module, which shows a dialog. The answer goes straight to git and is
never stored by GitSherpa (SPEC S-6). If the user has a credential helper,
the helper decides whether to remember it, as it would in a terminal.

The wrapper must be a single executable path (git passes no extra
arguments), so it is generated: a POSIX sh script that git, including Git for
Windows through its bundled sh, can run.
"""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

TEST_ENV = "GITSHERPA_ASKPASS_TEST"  # "username=alice;password=secret" for tests


def _is_secret(prompt: str) -> bool:
    p = prompt.lower()
    return any(w in p for w in ("password", "passphrase", "token", "pin"))


def answer_for_test(prompt: str, spec: str) -> str | None:
    values = dict(part.split("=", 1) for part in spec.split(";") if "=" in part)
    return values.get("password" if _is_secret(prompt) else "username")


def _answer(text: str) -> None:
    # A windowed (console-less) Windows build has sys.stdout = None, but git
    # still hands it a pipe as handle 1, so write to the file descriptor.
    data = (text + "\n").encode("utf-8")
    if sys.stdout is not None:
        sys.stdout.flush()
    os.write(1, data)


def main(argv: list[str]) -> int:
    prompt = argv[0] if argv else "Password:"
    spec = os.environ.get(TEST_ENV)
    if spec is not None:
        ans = answer_for_test(prompt, spec)
        if ans is None:
            return 1
        _answer(ans)
        return 0

    from PySide6.QtWidgets import QApplication, QInputDialog, QLineEdit

    app = QApplication.instance() or QApplication([])
    app.setApplicationDisplayName("Sherpa for Git")
    secret = _is_secret(prompt)
    hint = ("\n\nFor GitHub over HTTPS, use a personal access token, not your account password."
            if secret and "github" in prompt.lower() else "")
    text, ok = QInputDialog.getText(
        None, "Git needs to sign in", prompt.strip() + hint,
        QLineEdit.EchoMode.Password if secret else QLineEdit.EchoMode.Normal)
    if not ok:
        return 1  # git treats a failed askpass as "no credentials" and reports auth failure
    _answer(text)
    return 0


def wrapper_script(python: str, frozen: bool) -> str:
    def q(s: str) -> str:
        return "'" + s.replace("'", "'\"'\"'") + "'"

    exe = Path(python).as_posix()
    if frozen:
        return f"#!/bin/sh\nexec {q(exe)} --askpass \"$@\"\n"
    return f"#!/bin/sh\nexec {q(exe)} -m gitsherpa.askpass \"$@\"\n"


def ensure_wrapper(folder: Path) -> Path:
    """Write (or refresh) the wrapper script in `folder` and return its path."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "gitsherpa-askpass"
    content = wrapper_script(sys.executable, bool(getattr(sys, "frozen", False)))
    if not path.is_file() or path.read_text() != content:
        path.write_text(content, newline="\n")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    return path


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
