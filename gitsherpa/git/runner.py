"""Synchronous git runner and shared helpers. Qt-free, so it can be tested headless.

The UI uses gitsherpa.git.qrunner (asynchronous, QProcess). Both build the same
command line and environment, so a command behaves the same in either.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

# Options passed to every git call. They are kept out of the displayed command,
# because the user would never need to type them.
#   core.quotepath=off  -> report non-ASCII paths as-is instead of "\303\251" escapes
#   color.ui=false      -> no ANSI colour codes in output we parse
#   core.pager=cat      -> never wait on a pager
BASE_OPTIONS: tuple[str, ...] = (
    "-c", "core.quotepath=off",
    "-c", "color.ui=false",
    "-c", "core.pager=cat",
)

# Set by the app at startup (SPEC O-5): the GUI credential prompt wrapper.
ASKPASS: str | None = None

_PLACEHOLDER = re.compile(r"^<[a-z][a-z0-9 _-]*>$")
_SAFE = re.compile(r"^[A-Za-z0-9_@%+=:,./^~-]+$")


def git_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Environment for git child processes."""
    env = dict(os.environ)
    # English messages, so error translation (SPEC H-7) can match them.
    # C.UTF-8 rather than C, so UTF-8 file names and messages survive.
    env["LC_ALL"] = "C.UTF-8"
    env["LANGUAGE"] = "C"
    # Never hang waiting for a username/password on a terminal nobody can see.
    # Credential helpers and the SSH agent still work (SPEC S-6).
    env["GIT_TERMINAL_PROMPT"] = "0"
    # Read-only commands such as `status` would otherwise take index.lock to
    # refresh stat data. Skipping that avoids clashing with the user's terminal
    # or editor running git in the same repository at the same moment.
    env["GIT_OPTIONAL_LOCKS"] = "0"
    # Never launch an editor nobody can see. ":" is the shell no-op, run through
    # git's own sh, so it works on Windows too. `merge --continue` keeps the
    # prepared message; a bare `commit` with no -m aborts on the empty message.
    env["GIT_EDITOR"] = ":"
    # GUI sign-in prompt, unless the user already set their own.
    if ASKPASS and "GIT_ASKPASS" not in os.environ:
        env["GIT_ASKPASS"] = ASKPASS
        env.setdefault("SSH_ASKPASS", ASKPASS)
        env.setdefault("SSH_ASKPASS_REQUIRE", "force")  # no terminal, so always use it
    if extra:
        env.update(extra)
    return env


def find_git() -> str | None:
    """Path to the git executable, or None if git is not installed."""
    return shutil.which("git")


def format_command(args: list[str] | tuple[str, ...]) -> str:
    """Render a git command the way a user would type it.

    `args` excludes the leading "git" and BASE_OPTIONS. Placeholders such as
    "<file>" are left unquoted so the preview reads naturally.
    """
    parts = ["git"]
    for a in args:
        if _PLACEHOLDER.match(a) or _SAFE.match(a):
            parts.append(a)
        elif "'" not in a:
            parts.append(f"'{a}'")
        else:
            parts.append('"' + a.replace("\\", "\\\\").replace('"', '\\"') + '"')
    return " ".join(parts)


def decode(data: bytes) -> str:
    """Decode git output. surrogateescape keeps non-UTF-8 file names round-trippable."""
    return data.decode("utf-8", errors="surrogateescape")


@dataclass
class GitResult:
    args: list[str]
    cwd: str | None
    returncode: int
    stdout: bytes
    stderr: bytes
    duration_s: float
    started_at: float = field(default_factory=time.time)
    cancelled: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.cancelled

    @property
    def out(self) -> str:
        return decode(self.stdout)

    @property
    def err(self) -> str:
        return decode(self.stderr)

    @property
    def display(self) -> str:
        return format_command(self.args)


class GitNotFoundError(RuntimeError):
    pass


# A windowed (frozen) build on Windows has no console, so every console child
# such as git would flash a window of its own. QProcess avoids this itself.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def run_git(
    args: list[str],
    cwd: str | Path | None = None,
    *,
    input_bytes: bytes | None = None,
    git: str | None = None,
    timeout: float | None = None,
    env: dict[str, str] | None = None,
) -> GitResult:
    """Run git synchronously. Never raises on a non-zero exit; check result.ok."""
    exe = git or find_git()
    if exe is None:
        raise GitNotFoundError("git was not found on PATH")
    start = time.monotonic()
    wall = time.time()
    proc = subprocess.run(
        [exe, *BASE_OPTIONS, *args],
        cwd=str(cwd) if cwd is not None else None,
        input=input_bytes,
        capture_output=True,
        env=git_env(env),
        timeout=timeout,
        creationflags=NO_WINDOW,
    )
    return GitResult(
        args=list(args),
        cwd=str(cwd) if cwd is not None else None,
        returncode=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
        duration_s=time.monotonic() - start,
        started_at=wall,
    )


MIN_GIT_VERSION = (2, 30, 0)
