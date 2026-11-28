"""The practice project for the first-run tour (SPEC F-11).

A small, throw-away repository with one snapshot already saved, one changed
file and one new file, so every step of the tour has something real to show.
It lives in GitSherpa's own data folder, never among the user's projects, and
can be rebuilt from scratch at any time.
"""

from __future__ import annotations

import os
import shutil
import stat
from pathlib import Path

from .git.runner import run_git

FOLDER_NAME = "Practice project"

# The first snapshot is made in the tour's name, so the user's own identity is
# still asked for (and explained) before *their* first snapshot.
_AUTHOR = ["-c", "user.name=Sherpa for Git", "-c", "user.email=practice@gitsherpa.invalid",
           "-c", "commit.gpgsign=false"]

README = """# Practice project

This folder was made by Sherpa for Git so you can try things safely.
Nothing here matters: change it, break it, delete it.

Open notes.txt in any text editor, change a line, save it, and watch
Sherpa for Git notice.
"""

NOTES_V1 = """Shopping list
- bread
- milk
"""

NOTES_V2 = """Shopping list
- bread
- milk
- tea
"""

IDEAS = """Ideas
- learn Git with Sherpa for Git
"""


class PracticeError(RuntimeError):
    pass


def remove_tree(path: Path) -> None:
    """shutil.rmtree that also removes read-only files.

    Git writes its object files read-only, and on Windows a read-only file
    can't be deleted until that flag is cleared.
    """
    def clear_and_retry(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)

    shutil.rmtree(path, onexc=clear_and_retry)


def create(parent: Path, git: str | None = None) -> Path:
    """Build a fresh practice project under `parent` and return its folder.

    An existing practice project there is replaced.
    """
    folder = Path(parent) / FOLDER_NAME
    if folder.exists():
        remove_tree(folder)
    folder.mkdir(parents=True)

    def g(*args: str) -> None:
        r = run_git(list(args), folder, git=git)
        if not r.ok:
            raise PracticeError(f"{r.display}: {r.err.strip()}")

    g("init", "-q", "-b", "main")
    (folder / "README.md").write_text(README, encoding="utf-8", newline="\n")
    (folder / "notes.txt").write_text(NOTES_V1, encoding="utf-8", newline="\n")
    g("add", "README.md", "notes.txt")
    g(*_AUTHOR, "commit", "-q", "-m", "Start the practice project",
      "-m", "Made by Sherpa for Git for the guided tour.")
    # Work in progress for the tour: one changed file, one new file.
    (folder / "notes.txt").write_text(NOTES_V2, encoding="utf-8", newline="\n")
    (folder / "ideas.txt").write_text(IDEAS, encoding="utf-8", newline="\n")
    return folder


def location(data_dir: Path) -> Path:
    return Path(data_dir) / "practice" / FOLDER_NAME


def ensure(data_dir: Path, git: str | None = None) -> Path:
    """The practice project in `data_dir`, created if it doesn't exist yet."""
    path = location(data_dir)
    if (path / ".git").is_dir():
        return path
    return create(path.parent, git=git)
