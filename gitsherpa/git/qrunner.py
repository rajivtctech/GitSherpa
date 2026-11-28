"""Asynchronous git runner on QProcess, plus the command log (SPEC P-4, N-3)."""

from __future__ import annotations

import time
from dataclasses import dataclass

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from .runner import BASE_OPTIONS, GitNotFoundError, GitResult, find_git, git_env


@dataclass
class LogEntry:
    result: GitResult
    label: str  # human description, e.g. the action label
    quiet: bool = False  # background refresh: recorded, hidden from the log view by default


class CommandLog(QObject):
    """Records every git command GitSherpa runs (SPEC P-4)."""

    entry_added = Signal(object)  # LogEntry

    def __init__(self, max_entries: int = 1000, parent: QObject | None = None):
        super().__init__(parent)
        self._entries: list[LogEntry] = []
        self._max = max_entries

    def add(self, result: GitResult, label: str = "", quiet: bool = False) -> None:
        entry = LogEntry(result, label, quiet)
        self._entries.append(entry)
        if len(self._entries) > self._max:
            del self._entries[: len(self._entries) - self._max]
        self.entry_added.emit(entry)

    @property
    def entries(self) -> list[LogEntry]:
        return list(self._entries)


class GitProcess(QObject):
    """One running git command. Emits `progress` lines and `finished` once."""

    progress = Signal(str)  # stderr lines, e.g. "Receiving objects:  42%"
    finished = Signal(object)  # GitResult

    def __init__(self, git: str, args: list[str], cwd: str | None,
                 input_bytes: bytes | None = None, parent: QObject | None = None,
                 env: dict[str, str] | None = None):
        super().__init__(parent)
        self.args = list(args)
        self.cwd = cwd
        self._input = input_bytes
        self._stdout = bytearray()
        self._stderr = bytearray()
        self._partial = ""
        self._cancelled = False
        self._t0 = 0.0
        self._wall = 0.0

        self._proc = QProcess(self)
        self._proc.setProgram(git)
        self._proc.setArguments([*BASE_OPTIONS, *args])
        if cwd:
            self._proc.setWorkingDirectory(cwd)
        penv = QProcessEnvironment()
        for k, v in git_env(env).items():
            penv.insert(k, v)
        self._proc.setProcessEnvironment(penv)
        self._proc.readyReadStandardOutput.connect(self._on_stdout)
        self._proc.readyReadStandardError.connect(self._on_stderr)
        self._proc.finished.connect(self._on_finished)
        self._proc.errorOccurred.connect(self._on_error)
        self._done = False

    def start(self) -> None:
        self._t0 = time.monotonic()
        self._wall = time.time()
        self._proc.start()
        if self._input is not None:
            self._proc.write(self._input)
        self._proc.closeWriteChannel()

    def cancel(self) -> None:
        if self._proc.state() != QProcess.ProcessState.NotRunning:
            self._cancelled = True
            self._proc.terminate()
            if not self._proc.waitForFinished(2000):
                self._proc.kill()

    def _on_stdout(self) -> None:
        self._stdout += bytes(self._proc.readAllStandardOutput())

    def _on_stderr(self) -> None:
        chunk = bytes(self._proc.readAllStandardError())
        self._stderr += chunk
        # git redraws progress with \r; treat \r and \n alike as line ends.
        text = self._partial + chunk.decode("utf-8", errors="replace")
        lines = text.replace("\r", "\n").split("\n")
        self._partial = lines.pop()
        for line in lines:
            if line.strip():
                self.progress.emit(line)

    def _on_finished(self, code: int, _status) -> None:
        self._finish(code)

    def _on_error(self, err) -> None:
        if err == QProcess.ProcessError.FailedToStart:
            self._stderr += f"Could not start git: {self._proc.errorString()}".encode()
            self._finish(-1)

    def _finish(self, code: int) -> None:
        if self._done:
            return
        self._done = True
        self._on_stdout()
        self.finished.emit(GitResult(
            args=self.args, cwd=self.cwd, returncode=code,
            stdout=bytes(self._stdout), stderr=bytes(self._stderr),
            duration_s=time.monotonic() - self._t0, started_at=self._wall,
            cancelled=self._cancelled,
        ))


class GitRunner(QObject):
    """Starts GitProcess objects for one repository and logs every result."""

    def __init__(self, log: CommandLog, repo: str | None = None,
                 git: str | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self.log = log
        self.repo = repo
        self.git = git or find_git()
        self._running: set[GitProcess] = set()

    def start(self, args: list[str], on_done=None, *, label: str = "",
              input_bytes: bytes | None = None, cwd: str | None = None,
              quiet: bool = False, env: dict[str, str] | None = None) -> GitProcess:
        if self.git is None:
            raise GitNotFoundError("git was not found on PATH")
        p = GitProcess(self.git, args, cwd or self.repo, input_bytes, self, env=env)
        self._running.add(p)

        def done(result: GitResult) -> None:
            self._running.discard(p)
            self.log.add(result, label, quiet)
            if on_done is not None:
                on_done(result)
            p.deleteLater()

        p.finished.connect(done)
        p.start()
        return p

    @property
    def busy(self) -> bool:
        return bool(self._running)

    def cancel_all(self) -> None:
        for p in list(self._running):
            p.cancel()
