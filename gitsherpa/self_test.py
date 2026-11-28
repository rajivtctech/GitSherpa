"""`gitsherpa --self-test [REPORT]`: check an installed build works (SPEC N-6).

Used by the release workflow on each platform and to check a build on a
machine of the user's own. It touches nothing outside a temporary folder:
it finds git, loads the help and actions, builds a practice project, checks
the sign-in helper round-trips through git, and opens the main window on the
practice project. The report goes to REPORT if given (a windowed Windows
build has no console), and to stdout when there is one.
"""

from __future__ import annotations

import os
import platform
import sys
import tempfile
import time
import traceback
from pathlib import Path


def _checks(tmp: Path) -> list[tuple[str, bool, str]]:
    from . import __version__, practice
    from .actions.registry import default_registry
    from .askpass import TEST_ENV, ensure_wrapper
    from .git.parsers import STATUS_ARGS, parse_status, parse_version
    from .git.runner import MIN_GIT_VERSION, find_git, run_git
    from .help.catalog import default_catalog

    out: list[tuple[str, bool, str]] = []

    def check(name: str, fn) -> object:
        try:
            ok, detail, value = fn()
        except Exception as e:  # noqa: BLE001 (report every failure, keep going)
            ok, detail, value = False, f"{type(e).__name__}: {e}", None
            traceback.print_exc(file=sys.stderr) if sys.stderr else None
        out.append((name, ok, detail))
        return value

    out.append(("version", True, f"{__version__} on {platform.platform()}, "
                f"Python {platform.python_version()}, frozen={bool(getattr(sys, 'frozen', False))}"))

    def git_found():
        git = find_git()
        if git is None:
            return False, "git not found on PATH", None
        ver = parse_version(run_git(["--version"], git=git).out)
        return (ver is not None and ver >= MIN_GIT_VERSION,
                f"{git} {'.'.join(map(str, ver)) if ver else '?'}", git)

    git = check("git", git_found)

    def help_and_actions():
        reg, cat = default_registry(), default_catalog()
        problems = cat.problems(reg)
        return not problems, f"{len(reg)} actions, {len(cat.entries)} help entries" + (
            f"; problems: {problems[:3]}" if problems else ""), None

    check("help", help_and_actions)
    if git is None:
        return out

    def make_practice():
        path = practice.create(tmp / "practice", git)
        st = parse_status(run_git(STATUS_ARGS, path, git=git).stdout)
        names = sorted(e.path for e in st.entries)
        return names == ["ideas.txt", "notes.txt"], f"{path} changes={names}", path

    repo = check("practice project", make_practice)

    def askpass():
        wrapper = ensure_wrapper(tmp / "askpass")
        r = run_git(["-c", "credential.helper=", "credential", "fill"], tmp, git=git,
                    input_bytes=b"protocol=https\nhost=example.com\n\n", timeout=60,
                    env={"GIT_ASKPASS": str(wrapper), TEST_ENV: "username=alice;password=s3cret"})
        got = r.out.replace("\r", "")
        ok = "username=alice\n" in got and "password=s3cret\n" in got
        return ok, "credential fill through the askpass wrapper" + (
            "" if ok else f" failed: exit {r.returncode}, {r.err.strip()[:300]}"), None

    check("sign-in helper", askpass)

    def window():
        from PySide6.QtCore import QCoreApplication, QEvent, QSettings
        from PySide6.QtWidgets import QApplication

        from .levels import RAIL_STEPS
        from .ui.main_window import MainWindow

        app = QApplication.instance() or QApplication([sys.argv[0]])
        settings = QSettings(str(tmp / "settings.ini"), QSettings.Format.IniFormat)
        win = MainWindow(settings=settings, check_git=False, open_last=False)
        try:
            if repo is None or not win.open_repo(repo):
                return False, "could not open the practice project", None
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                app.processEvents()
                st = win.model.status
                if st is not None and st.entries:
                    break
                time.sleep(0.02)
            st = win.model.status
            n = len(st.entries) if st else 0
            ok = n == 2 and win.rail.count() >= len(RAIL_STEPS) - 1
            return ok, f"rail {win.rail.count()} steps, {n} changes shown", None
        finally:
            win.runner.cancel_all()
            win.model.close(emit=False)
            win.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    check("main window", window)
    return out


def main(argv: list[str]) -> int:
    report = Path(argv[0]) if argv else None
    with tempfile.TemporaryDirectory(prefix="gitsherpa-selftest-") as d:
        try:
            results = _checks(Path(d))
        except Exception:  # noqa: BLE001
            results = [("self-test", False, traceback.format_exc())]
    lines = [f"{'PASS' if ok else 'FAIL'}  {name}: {detail}" for name, ok, detail in results]
    passed = all(ok for _, ok, _ in results)
    lines.append("RESULT: " + ("PASS" if passed else "FAIL"))
    text = "\n".join(lines) + "\n"
    if report is not None:
        report.write_text(text, encoding="utf-8")
    if sys.stdout is not None:
        sys.stdout.write(text)
        sys.stdout.flush()
    else:
        try:
            os.write(1, text.encode())
        except OSError:
            pass
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
