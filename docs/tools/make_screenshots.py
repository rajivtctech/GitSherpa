"""Render the User Guide screenshots from real scratch repositories.

    QT_QPA_PLATFORM=offscreen python docs/tools/make_screenshots.py WORKDIR [OUTDIR]

Each scene builds a repository in WORKDIR with git, opens it in the real main
window and grabs the window (or a dialog) to a PNG at 2x scale. A private git
config with a demo identity is used, so nothing from the machine's own
~/.gitconfig appears in a picture. Rerun after any UI change.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "2")

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

WORK = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else ROOT / "docs" / "user-guide" / "images"
if WORK.exists():
    shutil.rmtree(WORK)
WORK.mkdir(parents=True)
OUT.mkdir(parents=True, exist_ok=True)
CFG = WORK / "gitconfig"
CFG.write_text("[init]\n\tdefaultBranch = main\n[user]\n\tname = Asha Verma\n"
               "\temail = asha@example.com\n[commit]\n\tgpgsign = false\n[credential]\n\thelper = store\n")
os.environ["GIT_CONFIG_GLOBAL"] = str(CFG)
os.environ["GIT_CONFIG_NOSYSTEM"] = "1"
os.environ["GIT_AUTHOR_DATE"] = os.environ["GIT_COMMITTER_DATE"] = "2026-11-20T10:00:00+05:30"

from PySide6.QtCore import QEventLoop, QSettings, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog, QStyleFactory  # noqa: E402

app = QApplication([sys.argv[0]])
app.setStyle(QStyleFactory.create("Fusion"))
app.setOrganizationName("TCTech-shots")
app.setApplicationName("gitsherpa-shots")
app.setApplicationDisplayName("Sherpa for Git")

from gitsherpa import practice  # noqa: E402
from gitsherpa.levels import Level, Step  # noqa: E402
from gitsherpa.ui import executor as ex  # noqa: E402
from gitsherpa.ui.main_window import MainWindow  # noqa: E402

TICK = [0]


def git(cwd: Path, *args: str, env: dict | None = None) -> str:
    e = dict(os.environ)
    TICK[0] += 60  # distinct, increasing commit times
    stamp = f"@{1795580000 + TICK[0]} +0530"
    e["GIT_AUTHOR_DATE"] = e["GIT_COMMITTER_DATE"] = stamp
    e.update(env or {})
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=e)
    if r.returncode not in (0, 1):
        raise SystemExit(f"git {' '.join(args)}: {r.stderr}")
    return r.stdout


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def commit(repo: Path, msg: str, **files: str) -> None:
    for name, text in files.items():
        write(repo / name.replace("__", "/").replace("_DOT_", "."), text)
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", msg)


def pump(seconds: float = 0.4) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 30)
        time.sleep(0.01)


def settle(win: MainWindow, extra: float = 0.3) -> None:
    end = time.monotonic() + 15
    while time.monotonic() < end:
        pump(0.05)
        if not win.model.busy and not win.executor.in_flight:
            break
    pump(extra)


def new_window(level: Level, name: str) -> MainWindow:
    settings = QSettings(str(WORK / f"{name}.ini"), QSettings.Format.IniFormat)
    settings.setValue("level", int(level))
    win = MainWindow(settings=settings, check_git=False, open_last=False)
    win.resize(1360, 860)
    win.show()
    pump(0.2)
    return win


def shot(widget, name: str) -> None:
    pump(0.15)
    pix = widget.grab()
    pix.save(str(OUT / f"{name}.png"))
    print(f"{name}.png  {pix.width()}x{pix.height()}")


def close(win: MainWindow) -> None:
    win.runner.cancel_all()
    win.model.close(emit=False)
    win.close()
    win.deleteLater()
    pump(0.1)


def project(name: str) -> Path:
    p = WORK / "Projects" / name
    p.mkdir(parents=True)
    git(p, "init", "-q")
    return p


RECIPE = "# Mango lassi\n\nServes 2.\n\n## Ingredients\n- 2 ripe mangoes\n- 1 cup yoghurt\n- 1/2 cup milk\n- 2 tsp sugar\n"
APP = ('"""Kitchen timer."""\n\nimport time\n\n\ndef countdown(minutes: int) -> None:\n'
       '    for left in range(minutes * 60, 0, -1):\n        print(f"{left // 60}:{left % 60:02d}", end="\\r")\n'
       '        time.sleep(1)\n    print("Done!")\n')


def recipes_repo() -> Path:
    r = project("recipes")
    commit(r, "Start the recipe book", **{"README_DOT_md": "# Family recipes\n", "lassi_DOT_md": RECIPE})
    commit(r, "Add the kitchen timer", **{"timer_DOT_py": APP})
    commit(r, "Add a chai recipe", **{"chai_DOT_md": "# Masala chai\n\n- 2 cups water\n- 1 cup milk\n- 2 tsp tea\n- ginger, cardamom\n"})
    return r


def scene_welcome_and_tour() -> None:
    win = new_window(Level.BASECAMP, "welcome")
    shot(win, "main-empty")
    from gitsherpa.ui.welcome import TourCard, WelcomeDialog
    dlg = WelcomeDialog(win.catalog, Level.BASECAMP, win.runner.git, need_identity=True)
    dlg.show()
    shot(dlg, "welcome")
    dlg.close()
    win.data_dir = lambda: WORK / "appdata"
    win.start_tour()
    settle(win)
    win.tour.close()
    for i, name in ((0, "tour-intro"), (3, "tour-step3")):
        card = TourCard(win)
        card.show_page(i)
        settle(win)
        card.show()
        shot(card, name)
        if i == 3:
            row = next(j for j in range(win.pages[Step.CHANGES].list.count())
                       if "notes" in win.pages[Step.CHANGES].list.item(j).text())
            win.pages[Step.CHANGES].list.setCurrentRow(row)
            settle(win)
            shot(win, "practice-changes")
        card.close()
    close(win)


def scene_everyday() -> None:
    r = recipes_repo()
    write(r / "lassi.md", RECIPE.replace("- 2 tsp sugar\n", "- 2 tsp sugar\n- a pinch of cardamom\n").replace("Serves 2", "Serves 4"))
    write(r / "kheer.md", "# Rice kheer\n\n- 1/4 cup rice\n- 1 litre milk\n- sugar, cardamom, nuts\n")
    win = new_window(Level.BASECAMP, "everyday")
    win.open_repo(r)
    settle(win)
    win.goto_step(Step.CHANGES)
    page = win.pages[Step.CHANGES]
    page.list.setCurrentRow(1)
    settle(win)
    shot(win, "changes")
    win.goto_step(Step.STAGE)
    sp = win.pages[Step.STAGE]
    sp.unstaged.setCurrentRow(0)
    settle(win)
    shot(win, "stage")
    from gitsherpa.ui.confirm import ConfirmationCard
    card = ConfirmationCard(win.registry.get("stage.add"), Level.BASECAMP, win.catalog,
                            can_execute=True, parent=win)
    card.show()
    shot(card, "confirm-basecamp")
    card.close()
    card = ConfirmationCard(win.registry.get("changes.discard"), Level.CLIMBER, win.catalog,
                            can_execute=True, parent=win)
    card.show()
    shot(card, "confirm-discard-climber")
    card.close()
    git(r, "add", "lassi.md")
    win.model.refresh()
    settle(win)
    win.goto_step(Step.COMMIT)
    cp = win.pages[Step.COMMIT]
    cp.summary.setText("Make the lassi serve four")
    cp.body.setPlainText("Doubled the servings and added cardamom, as Nani makes it.")
    settle(win)
    shot(win, "commit")
    # Same button, help at each level.
    win.goto_step(Step.STAGE)
    settle(win)
    for lv in (Level.BASECAMP, Level.SUMMIT):
        win.help.set_level(lv)
        win.help.show_key("action.stage.add")
        pump(0.1)
        shot(win.help, f"help-level{int(lv)}")
    win.help.set_level(Level.BASECAMP)
    close(win)


def scene_sync() -> None:
    r = recipes_repo_named("recipes-sync")
    bare = WORK / "server" / "recipes.git"
    bare.parent.mkdir(parents=True, exist_ok=True)
    git(bare.parent, "init", "-q", "--bare", str(bare))
    git(r, "remote", "add", "origin", str(bare))
    git(r, "push", "-q", "-u", "origin", "main")
    commit(r, "Add rice kheer", **{"kheer_DOT_md": "# Rice kheer\n"})
    # Show a realistic address, not the scratch folder (the tracking ref keeps "ahead 1").
    git(r, "remote", "set-url", "origin", "https://github.com/asha-verma/recipes.git")
    win = new_window(Level.BASECAMP, "sync")
    win.open_repo(r)
    settle(win)
    win.goto_step(Step.SYNC)
    settle(win)
    shot(win, "sync")
    close(win)
    # A project with no online copy yet.
    r2 = project("garden-notes")
    commit(r2, "First notes", **{"notes_DOT_txt": "Tomatoes: water daily.\n"})
    win = new_window(Level.BASECAMP, "sync2")
    win.open_repo(r2)
    settle(win)
    win.goto_step(Step.SYNC)
    settle(win)
    shot(win, "sync-connect")
    close(win)


def recipes_repo_named(name: str) -> Path:
    r = project(name)
    commit(r, "Start the recipe book", **{"README_DOT_md": "# Family recipes\n", "lassi_DOT_md": RECIPE})
    commit(r, "Add the kitchen timer", **{"timer_DOT_py": APP})
    return r


def scene_history_and_branches() -> None:
    r = recipes_repo_named("recipes-history")
    git(r, "switch", "-q", "-c", "desserts")
    commit(r, "Add rice kheer", **{"kheer_DOT_md": "# Rice kheer\n"})
    commit(r, "Add gajar halwa", **{"halwa_DOT_md": "# Gajar halwa\n"})
    git(r, "switch", "-q", "main")
    commit(r, "Timer: say Done in capitals", **{"timer_DOT_py": APP.replace("Done!", "DONE!")})
    git(r, "merge", "-q", "--no-ff", "desserts", "-m", "Bring in the desserts")
    commit(r, "Add a chai recipe", **{"chai_DOT_md": "# Masala chai\n"})
    git(r, "branch", "drinks")
    git(r, "tag", "-a", "v1.0", "-m", "First printed edition")
    win = new_window(Level.TREKKER, "history")
    win.open_repo(r)
    settle(win)
    win.goto_step(Step.HISTORY)
    settle(win, 0.8)
    hp = win.pages[Step.HISTORY]
    hp.tree.setCurrentItem(hp.tree.topLevelItem(2))
    settle(win)
    if hp.files.count():
        hp.files.setCurrentRow(0)
        settle(win)
    shot(win, "history")
    win.goto_step(Step.BRANCH)
    settle(win)
    shot(win, "branches")
    close(win)


def scene_conflict() -> None:
    r = project("recipes-conflict")
    commit(r, "Start", **{"lassi_DOT_md": RECIPE})
    git(r, "switch", "-q", "-c", "less-sugar")
    commit(r, "Less sugar", **{"lassi_DOT_md": RECIPE.replace("2 tsp sugar", "1 tsp sugar")})
    git(r, "switch", "-q", "main")
    commit(r, "Use honey", **{"lassi_DOT_md": RECIPE.replace("2 tsp sugar", "2 tsp honey")})
    git(r, "merge", "less-sugar")  # stops with a conflict
    win = new_window(Level.BASECAMP, "conflict")
    win.open_repo(r)
    settle(win)
    win.goto_step(Step.COMBINE)
    settle(win)
    cp = win.pages[Step.COMBINE]
    cp.files.setCurrentRow(0)
    settle(win, 0.6)
    shot(win, "conflict")
    close(win)


def scene_advanced() -> None:
    r = recipes_repo_named("recipes-advanced")
    for i in range(4):
        commit(r, f"Tweak the timer ({i + 1})", **{"timer_DOT_py": APP + f"# tweak {i + 1}\n"})
    win = new_window(Level.SUMMIT, "advanced")
    win.open_repo(r)
    settle(win)
    win.goto_step(Step.ADVANCED)
    settle(win)
    adv = win.pages[Step.ADVANCED]
    for tab, name in (("reflog", "adv-reflog"), ("settings", "adv-ignore"), ("stash", "adv-stash"),
                      ("bisect", "adv-bisect"), ("command", "adv-command")):
        adv.show_tab(tab)
        settle(win)
        if name == "adv-command":
            t = adv.tabs.currentWidget()
            t.input.setText("log --oneline -5")
            t.input.returnPressed.emit()
            settle(win, 0.6)
        shot(win, name)
    from gitsherpa.git.parsers import build_todo  # noqa: F401
    win.goto_step(Step.HISTORY)
    settle(win, 0.6)
    shot(win, "history-summit")
    from gitsherpa.ui.dialogs import InteractiveRebaseDialog
    log = git(r, "log", "--reverse", "--format=%H%x1f%s", "HEAD~4..HEAD").strip().splitlines()
    from gitsherpa.git.parsers import TodoItem
    items = [TodoItem("pick", h, s) for h, s in (ln.split("\x1f") for ln in log)]
    dlg = InteractiveRebaseDialog(items, parent=win)
    dlg.show()
    shot(dlg, "interactive-rebase")
    dlg.close()
    close(win)


def scene_dialogs() -> None:
    win = new_window(Level.BASECAMP, "dialogs")
    from gitsherpa.ui.dialogs import CloneDialog, IdentityDialog
    d = CloneDialog(win.catalog, Level.BASECAMP, "/home/asha/Projects", parent=win)
    d.url.setText("https://github.com/asha-verma/recipes.git")
    d.show()
    shot(d, "clone")
    d.close()
    d = IdentityDialog(win.catalog, Level.BASECAMP, "", "", repo_open=False, parent=win)
    d.setWindowTitle("Before your first snapshot: your name and email")
    d.show()
    shot(d, "identity")
    d.close()
    close(win)


ex.ConfirmationCard.exec = lambda self: ex.ConfirmationCard.DialogCode.Accepted
SCENES = [scene_welcome_and_tour, scene_everyday, scene_sync, scene_history_and_branches,
          scene_conflict, scene_advanced, scene_dialogs]
only = os.environ.get("SHOTS")
for scene in SCENES:
    if not only or scene.__name__ in only.split(","):
        scene()
