from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def isolated_git(tmp_path_factory, monkeypatch):
    """Keep tests independent of the developer's ~/.gitconfig and /etc/gitconfig."""
    cfg = tmp_path_factory.mktemp("gitcfg") / "config"
    cfg.write_text("[init]\n\tdefaultBranch = main\n[user]\n\tname = Test User\n"
                   "\temail = test@example.invalid\n[commit]\n\tgpgsign = false\n")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(cfg))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


def git(cwd: Path, *args: str) -> str:
    out = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    assert out.returncode == 0, f"git {' '.join(args)} failed: {out.stderr}"
    return out.stdout


@pytest.fixture
def repo(tmp_path) -> Path:
    """A repository with one commit containing a.txt."""
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q")
    (r / "a.txt").write_text("one\n")
    git(r, "add", "a.txt")
    git(r, "commit", "-q", "-m", "first")
    return r


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    app.setOrganizationName("TCTech-tests")
    app.setApplicationName("gitsherpa-tests")
    yield app


def pytest_sessionfinish(session, exitstatus):
    """Destroy leftover Qt objects while Python is still fully alive.

    Left to interpreter shutdown, PySide objects are torn down in arbitrary
    order. On Python 3.11 (where True/False are not yet immortal) that has
    crashed with "bool_dealloc" after every test had passed.
    """
    import gc

    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        return
    for w in app.topLevelWidgets():
        w.close()
        w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    gc.collect()
