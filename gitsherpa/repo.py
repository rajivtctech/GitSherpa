"""RepoModel: the open repository's state, kept fresh (SPEC F-2)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QObject, QTimer, Signal

from .git.parsers import BRANCH_ARGS, STATUS_ARGS, Branch, Status, parse_branches, parse_status
from .git.qrunner import GitRunner
from .git.runner import GitResult, run_git

MAX_WATCHED_DIRS = 400


def resolve_repo(path: str | Path) -> Path | None:
    """The top folder of the repository containing `path`, or None."""
    p = Path(path)
    if not p.is_dir():
        return None
    r = run_git(["rev-parse", "--show-toplevel"], p)
    if not r.ok:
        return None
    return Path(r.out.strip())


class RepoModel(QObject):
    """Holds Status and branches for the open repository.

    Refreshes are asynchronous and coalesced: a request made while one is
    running sets a flag, and exactly one more refresh follows.
    """

    repo_changed = Signal()  # a repository was opened or closed
    status_changed = Signal(object)  # Status
    branches_changed = Signal(list)  # list[Branch]
    refresh_failed = Signal(object)  # GitResult

    def __init__(self, runner: GitRunner, parent: QObject | None = None):
        super().__init__(parent)
        self.runner = runner
        self.path: Path | None = None
        self.git_dir: Path | None = None
        self.status: Status | None = None
        self.branches: list[Branch] = []
        self._busy = False
        self._pending = False
        self._watcher = QFileSystemWatcher(self)
        self._watcher.directoryChanged.connect(self._on_fs_event)
        self._watcher.fileChanged.connect(self._on_fs_event)
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(350)
        self._debounce.timeout.connect(self.refresh)

    # ------------------------------------------------------------ open/close

    @property
    def is_open(self) -> bool:
        return self.path is not None

    def open(self, path: str | Path) -> bool:
        top = resolve_repo(path)
        if top is None:
            return False
        self.close(emit=False)
        self.path = top
        gd = run_git(["rev-parse", "--absolute-git-dir"], top)
        self.git_dir = Path(gd.out.strip()) if gd.ok else top / ".git"
        self.runner.repo = str(top)
        self.status = None
        self.branches = []
        self.repo_changed.emit()
        self.refresh()
        return True

    def close(self, emit: bool = True) -> None:
        paths = self._watcher.files() + self._watcher.directories()
        if paths:
            self._watcher.removePaths(paths)
        self.path = None
        self.git_dir = None
        self.runner.repo = None
        self.status = None
        self.branches = []
        if emit:
            self.repo_changed.emit()

    def run_sync(self, args: list[str], label: str = "") -> GitResult:
        """Run a quick local git command now, logged like any other."""
        r = run_git(args, self.path, git=self.runner.git)
        self.runner.log.add(r, label)
        return r

    # ------------------------------------------------------------ refresh

    def request_refresh(self) -> None:
        """Debounced refresh, for bursts of filesystem events."""
        if self.is_open:
            self._debounce.start()

    def refresh(self) -> None:
        if not self.is_open:
            return
        if self._busy:
            self._pending = True
            return
        self._busy = True
        repo_at_start = self.path
        self.runner.start(STATUS_ARGS, lambda r: self._on_status(r, repo_at_start),
                          label="Refresh status", quiet=True)

    def _on_status(self, r: GitResult, repo_at_start: Path | None) -> None:
        if repo_at_start != self.path:  # repository changed meanwhile
            self._finish()
            return
        if not r.ok:
            self.refresh_failed.emit(r)
            self._finish()
            return
        self.status = parse_status(r.stdout)
        self.status_changed.emit(self.status)
        self.runner.start(BRANCH_ARGS, lambda br: self._on_branches(br, repo_at_start),
                          label="List branches", quiet=True)

    def _on_branches(self, r: GitResult, repo_at_start: Path | None) -> None:
        if r.ok and repo_at_start == self.path:
            self.branches = parse_branches(r.out)
            self.branches_changed.emit(self.branches)
            self._update_watches()
        self._finish()

    def _finish(self) -> None:
        self._busy = False
        if self._pending:
            self._pending = False
            self.refresh()

    @property
    def busy(self) -> bool:
        return self._busy

    # ------------------------------------------------------------ watching

    def _update_watches(self) -> None:
        """Watch the repository root, .git, its first-level folders and the
        folders of changed files. Folder watches see files added, removed or
        renamed. In-place edits are caught by the refresh on window activation."""
        if self.path is None:
            return
        want: set[str] = {str(self.path), str(self.path / ".git")}
        heads = self.path / ".git" / "refs" / "heads"
        if heads.is_dir():
            want.add(str(heads))
        try:
            for child in sorted(self.path.iterdir()):
                if child.is_dir() and not child.name.startswith("."):
                    want.add(str(child))
                    if len(want) >= MAX_WATCHED_DIRS // 2:
                        break
        except OSError:
            pass
        if self.status:
            for e in self.status.entries:
                parent = (self.path / e.path).parent
                if parent.is_dir():
                    want.add(str(parent))
                if len(want) >= MAX_WATCHED_DIRS:
                    break
        have = set(self._watcher.directories())
        if want - have:
            self._watcher.addPaths(sorted(want - have))
        if have - want:
            self._watcher.removePaths(sorted(have - want))

    def _on_fs_event(self, _path: str) -> None:
        self.request_refresh()

    # ------------------------------------------------------------ queries

    @property
    def current_branch(self) -> str | None:
        return self.status.branch.head if self.status else None

    @property
    def local_branches(self) -> list[Branch]:
        return [b for b in self.branches if not b.is_remote]

    @property
    def operation(self) -> str | None:
        """A half-finished operation: "merge", "revert", "cherry-pick", "rebase" or None."""
        if self.git_dir is None:
            return None
        g = self.git_dir
        if (g / "rebase-merge").is_dir() or (g / "rebase-apply").is_dir():
            return "rebase"
        if (g / "MERGE_HEAD").is_file():
            return "merge"
        if (g / "CHERRY_PICK_HEAD").is_file():
            return "cherry-pick"
        if (g / "REVERT_HEAD").is_file():
            return "revert"
        return None

    @property
    def bisecting(self) -> bool:
        return self.git_dir is not None and (self.git_dir / "BISECT_LOG").is_file()

    def remotes(self) -> dict[str, str]:
        """Remote name -> fetch URL."""
        r = run_git(["remote", "-v"], self.path, git=self.runner.git)
        out: dict[str, str] = {}
        for line in r.out.splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[2] == "(fetch)":
                out[parts[0]] = parts[1]
        return out

    def stash_entries(self) -> list[tuple[str, str, int]]:
        """(ref, message, unix time), newest first."""
        r = run_git(["stash", "list", "--format=%gd%x1f%gs%x1f%ct"], self.path, git=self.runner.git)
        out = []
        for line in r.out.splitlines():
            f = line.split("\x1f")
            if len(f) == 3:
                out.append((f[0], f[1], int(f[2] or 0)))
        return out

    def tags(self) -> list[tuple[str, str, str]]:
        """(name, short commit id, message), newest first."""
        r = run_git(["for-each-ref", "--sort=-creatordate",
                     "--format=%(refname:short)%1f%(objectname:short)%1f%(contents:subject)",
                     "refs/tags"], self.path, git=self.runner.git)
        return [tuple(line.split("\x1f", 2)) for line in r.out.splitlines()  # type: ignore[misc]
                if line.count("\x1f") == 2]

    def conflict_version(self, path: str, stage: int) -> bytes | None:
        """A conflicted file's version: 1 = common ancestor, 2 = yours, 3 = theirs.
        None if that side has no version (the file was added or deleted there)."""
        r = run_git(["show", f":{stage}:{path}"], self.path, git=self.runner.git)
        return r.stdout if r.ok else None

    def operation_subject(self) -> str:
        """First line of the prepared message, e.g. "Merge branch 'feature' into main"."""
        if self.git_dir is None:
            return ""
        f = self.git_dir / "MERGE_MSG"
        try:
            return f.read_text(errors="replace").splitlines()[0] if f.is_file() else ""
        except (OSError, IndexError):
            return ""

    def credential_helper(self, url: str) -> str | None:
        """The credential helper git would use for `url`, or None."""
        r = run_git(["config", "--get-urlmatch", "credential.helper", url], self.path,
                    git=self.runner.git)
        return r.out.strip() if r.ok and r.out.strip() else None

    def config_get(self, key: str) -> str | None:
        r = run_git(["config", "--get", key], self.path, git=self.runner.git)
        return r.out.strip() if r.ok and r.out.strip() else None
