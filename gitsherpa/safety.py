"""Safety backups taken before destructive actions (SPEC S-2).

With a HEAD commit, uncommitted work is captured with `git stash create`. That
writes a commit object of the index and working tree without touching either
and without adding to the stash list. The object is then pinned under
refs/gitsherpa/backup/<time>-<action>, so garbage collection keeps it. Refs
under refs/gitsherpa/ are never pushed: a plain push only sends branches and
tags that are named or configured.

Before the first commit there is nothing for stash to compare with, so the
affected files are copied into .git/gitsherpa/backup/<time>-<action>/ instead.
"""

from __future__ import annotations

import re
import shutil
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from .git.runner import GitResult

BACKUP_PREFIX = "refs/gitsherpa/backup/"

RunSync = Callable[[list[str]], GitResult]


class BackupError(RuntimeError):
    pass


def _stamp(action_id: str) -> str:
    t = time.time()
    return time.strftime("%Y%m%d-%H%M%S", time.localtime(t)) + f"-{int(t * 1000) % 1000:03d}-{action_id}"


def backup_worktree(run: RunSync, repo: Path, action_id: str,
                    paths: Sequence[str] = (), unborn: bool = False) -> str | None:
    """Back up uncommitted work. Returns where it went, or None if there was nothing to save.

    Raises BackupError if the backup could not be made. The caller must then
    abort the destructive action.
    """
    stamp = _stamp(action_id)
    if unborn:
        dest = repo / ".git" / "gitsherpa" / "backup" / stamp
        copied = 0
        for p in paths:
            src = repo / p
            if src.is_file():
                (dest / p).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest / p)
                copied += 1
        return str(dest) if copied else None
    r = run(["stash", "create", f"gitsherpa backup before {action_id}"])
    if not r.ok:
        raise BackupError(r.err.strip() or "git stash create failed")
    oid = r.out.strip()
    if not oid:
        return None  # no uncommitted changes to lose
    ref = BACKUP_PREFIX + stamp
    r = run(["update-ref", "-m", f"gitsherpa: before {action_id}", ref, oid])
    if not r.ok:
        raise BackupError(r.err.strip() or "git update-ref failed")
    return ref


def backup_commit(run: RunSync, rev: str, action_id: str) -> str:
    """Pin an existing commit (for example a stash entry) under a backup ref."""
    r = run(["rev-parse", "-q", "--verify", rev])
    if not r.ok:
        raise BackupError(f"{rev} not found")
    ref = BACKUP_PREFIX + _stamp(action_id)
    if not run(["update-ref", "-m", f"gitsherpa: before {action_id}", ref, r.out.strip()]).ok:
        raise BackupError("git update-ref failed")
    return ref


def list_backups(run: RunSync) -> list[tuple[str, str]]:
    """(ref, oid) pairs, newest first."""
    r = run(["for-each-ref", "--sort=-refname", "--format=%(refname) %(objectname)", BACKUP_PREFIX])
    return [tuple(line.split(" ", 1)) for line in r.out.splitlines() if line]  # type: ignore[misc]


_STAMP_RE = re.compile(r"^(\d{8})-(\d{6})-")


def prune_backups(run: RunSync, repo: Path, max_age_days: int = 30,
                  now: float | None = None) -> int:
    """Delete backups older than `max_age_days` (SPEC S-5). Returns how many were removed."""
    cutoff = (now or time.time()) - max_age_days * 86400
    removed = 0
    for ref, _oid in list_backups(run):
        m = _STAMP_RE.match(ref.removeprefix(BACKUP_PREFIX))
        if m and time.mktime(time.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")) < cutoff:
            if run(["update-ref", "-d", ref]).ok:
                removed += 1
    folder = repo / ".git" / "gitsherpa" / "backup"
    if folder.is_dir():
        for d in folder.iterdir():
            m = _STAMP_RE.match(d.name)
            if m and time.mktime(time.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")) < cutoff:
                shutil.rmtree(d, ignore_errors=True)
                removed += 1
    return removed
