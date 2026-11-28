"""Parsers for git's machine-readable output. Pure functions on bytes/str, no I/O.

Each parser documents the exact command line it expects. Always use -z or
explicit separators: file names may legally contain spaces, tabs and newlines.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import Enum

from .runner import decode

# ---------------------------------------------------------------- version

_VERSION_RE = re.compile(r"git version (\d+)\.(\d+)(?:\.(\d+))?")


def parse_version(text: str) -> tuple[int, int, int] | None:
    """`git --version` -> (major, minor, patch).

    Handles "git version 2.53.0", "2.39.2.windows.1" and "2.39.3 (Apple Git-146)".
    """
    m = _VERSION_RE.search(text)
    if not m:
        return None
    return int(m.group(1)), int(m.group(2)), int(m.group(3) or 0)


# ---------------------------------------------------------------- status

class EntryKind(Enum):
    ORDINARY = "1"
    RENAMED = "2"  # rename or copy
    UNMERGED = "u"
    UNTRACKED = "?"
    IGNORED = "!"


@dataclass
class StatusEntry:
    kind: EntryKind
    path: str
    x: str = "."  # index (staged) state
    y: str = "."  # working-tree (unstaged) state
    orig_path: str | None = None
    score: str | None = None  # e.g. "R100"
    submodule: str = "N..."

    @property
    def staged(self) -> bool:
        return self.kind in (EntryKind.ORDINARY, EntryKind.RENAMED) and self.x != "."

    @property
    def unstaged(self) -> bool:
        return self.kind in (EntryKind.ORDINARY, EntryKind.RENAMED) and self.y != "."

    @property
    def conflicted(self) -> bool:
        return self.kind is EntryKind.UNMERGED

    @property
    def untracked(self) -> bool:
        return self.kind is EntryKind.UNTRACKED


@dataclass
class BranchStatus:
    oid: str | None = None  # None on an unborn branch ("(initial)")
    head: str | None = None  # None when HEAD is detached
    upstream: str | None = None
    ahead: int = 0
    behind: int = 0

    @property
    def detached(self) -> bool:
        return self.head is None

    @property
    def unborn(self) -> bool:
        return self.oid is None


@dataclass
class Status:
    branch: BranchStatus = field(default_factory=BranchStatus)
    entries: list[StatusEntry] = field(default_factory=list)
    stash_count: int = 0

    @property
    def staged(self) -> list[StatusEntry]:
        return [e for e in self.entries if e.staged]

    @property
    def unstaged(self) -> list[StatusEntry]:
        return [e for e in self.entries if e.unstaged]

    @property
    def untracked(self) -> list[StatusEntry]:
        return [e for e in self.entries if e.untracked]

    @property
    def conflicted(self) -> list[StatusEntry]:
        return [e for e in self.entries if e.conflicted]

    @property
    def clean(self) -> bool:
        return not any(e.kind is not EntryKind.IGNORED for e in self.entries)


STATUS_ARGS = ["status", "--porcelain=v2", "-z", "--branch", "--show-stash",
               "--untracked-files=all"]


def parse_status(data: bytes) -> Status:
    """Parse `git status --porcelain=v2 -z --branch --show-stash`.

    Records are NUL-terminated. A type-2 (rename/copy) record is followed by
    one extra NUL-terminated field holding the original path.
    """
    st = Status()
    records = data.split(b"\0")
    i = 0
    while i < len(records):
        rec = decode(records[i])
        i += 1
        if not rec:
            continue
        tag = rec[0]
        if tag == "#":
            _parse_header(rec, st)
        elif tag == "1":
            # 1 XY sub mH mI mW hH hI path
            f = rec.split(" ", 8)
            st.entries.append(StatusEntry(EntryKind.ORDINARY, f[8], f[1][0], f[1][1],
                                          submodule=f[2]))
        elif tag == "2":
            # 2 XY sub mH mI mW hH hI Xscore path  <NUL> origPath
            f = rec.split(" ", 9)
            orig = decode(records[i]) if i < len(records) else None
            i += 1
            st.entries.append(StatusEntry(EntryKind.RENAMED, f[9], f[1][0], f[1][1],
                                          orig_path=orig, score=f[8], submodule=f[2]))
        elif tag == "u":
            # u XY sub m1 m2 m3 mW h1 h2 h3 path
            f = rec.split(" ", 10)
            st.entries.append(StatusEntry(EntryKind.UNMERGED, f[10], f[1][0], f[1][1],
                                          submodule=f[2]))
        elif tag == "?":
            st.entries.append(StatusEntry(EntryKind.UNTRACKED, rec[2:], "?", "?"))
        elif tag == "!":
            st.entries.append(StatusEntry(EntryKind.IGNORED, rec[2:], "!", "!"))
    return st


def _parse_header(rec: str, st: Status) -> None:
    parts = rec.split(" ", 2)
    if len(parts) < 3:
        return
    key, val = parts[1], parts[2]
    b = st.branch
    if key == "branch.oid":
        b.oid = None if val == "(initial)" else val
    elif key == "branch.head":
        b.head = None if val == "(detached)" else val
    elif key == "branch.upstream":
        b.upstream = val
    elif key == "branch.ab":
        a, _, bh = val.partition(" ")
        b.ahead, b.behind = int(a.lstrip("+")), int(bh.lstrip("-"))
    elif key == "stash":
        st.stash_count = int(val)


# ---------------------------------------------------------------- branches

@dataclass
class Branch:
    name: str  # short name: "main" or "origin/main"
    full_ref: str
    oid: str
    is_remote: bool
    is_head: bool = False
    upstream: str | None = None
    ahead: int = 0
    behind: int = 0
    upstream_gone: bool = False
    subject: str = ""


# for-each-ref interpolates %XX hex escapes, so %1f is the unit separator.
BRANCH_ARGS = [
    "for-each-ref",
    "--format=%(refname)%1f%(objectname)%1f%(HEAD)%1f%(upstream:short)"
    "%1f%(upstream:track,nobracket)%1f%(contents:subject)",
    "refs/heads", "refs/remotes",
]

_TRACK_RE = re.compile(r"(ahead|behind) (\d+)")


def parse_branches(text: str) -> list[Branch]:
    out: list[Branch] = []
    for line in text.splitlines():
        if not line:
            continue
        f = line.split("\x1f")
        if len(f) < 6:
            continue
        ref, oid, head, upstream, track, subject = f[:6]
        if ref.endswith("/HEAD") and ref.startswith("refs/remotes/"):
            continue  # origin/HEAD is a pointer, not a branch
        remote = ref.startswith("refs/remotes/")
        name = ref.removeprefix("refs/remotes/" if remote else "refs/heads/")
        b = Branch(name=name, full_ref=ref, oid=oid, is_remote=remote,
                   is_head=head.strip() == "*", upstream=upstream or None,
                   subject=subject)
        if track == "gone":
            b.upstream_gone = True
        for kind, n in _TRACK_RE.findall(track):
            setattr(b, kind, int(n))
        out.append(b)
    return out


# ---------------------------------------------------------------- log

@dataclass
class Commit:
    oid: str
    parents: list[str]
    author_name: str
    author_email: str
    author_time: int  # Unix seconds
    refs: list[str]
    subject: str

    @property
    def short(self) -> str:
        return self.oid[:7]

    @property
    def is_merge(self) -> bool:
        return len(self.parents) > 1


# Fields: unit separator (0x1f). Records: record separator (0x1e).
LOG_FORMAT = "--format=%H%x1f%P%x1f%an%x1f%ae%x1f%at%x1f%D%x1f%s%x1e"


def log_args(max_count: int = 500, skip: int = 0, rev: str = "HEAD",
             all_refs: bool = False) -> list[str]:
    args = ["log", LOG_FORMAT, f"--max-count={max_count}", "--topo-order"]
    if skip:
        args.append(f"--skip={skip}")
    args.append("--all" if all_refs else rev)
    return args


def parse_log(text: str) -> list[Commit]:
    commits: list[Commit] = []
    for rec in text.split("\x1e"):
        rec = rec.strip("\n")
        if not rec:
            continue
        f = rec.split("\x1f")
        if len(f) < 7:
            continue
        oid, parents, an, ae, at, refs, subject = f[:7]
        commits.append(Commit(
            oid=oid,
            parents=parents.split() if parents else [],
            author_name=an,
            author_email=ae,
            author_time=int(at) if at else 0,
            refs=[r.strip() for r in refs.split(",") if r.strip()],
            subject=subject,
        ))
    return commits


# ---------------------------------------------------------------- numstat

@dataclass
class FileStat:
    path: str
    added: int | None  # None for binary files
    deleted: int | None
    orig_path: str | None = None

    @property
    def binary(self) -> bool:
        return self.added is None


def parse_numstat(data: bytes) -> list[FileStat]:
    """Parse `git diff --numstat -z` (also `show`/`log` with --numstat -z).

    Normal:  "<added>\\t<deleted>\\t<path>\\0"
    Rename:  "<added>\\t<deleted>\\t\\0<old>\\0<new>\\0"
    Binary:  "-\\t-\\t..."
    """
    out: list[FileStat] = []
    fields = data.split(b"\0")
    i = 0
    while i < len(fields):
        head = decode(fields[i])
        i += 1
        if not head.strip():
            continue
        # With `show`/`log`, a commit header line may precede; skip non-stat text.
        parts = head.lstrip("\n").split("\t", 2)
        if len(parts) != 3 or not _is_count(parts[0]) or not _is_count(parts[1]):
            continue
        added = None if parts[0] == "-" else int(parts[0])
        deleted = None if parts[1] == "-" else int(parts[1])
        if parts[2] == "":
            old = decode(fields[i]) if i < len(fields) else ""
            new = decode(fields[i + 1]) if i + 1 < len(fields) else ""
            i += 2
            out.append(FileStat(new, added, deleted, orig_path=old))
        else:
            out.append(FileStat(parts[2], added, deleted))
    return out


def _is_count(s: str) -> bool:
    return s == "-" or s.isdigit()


# ---------------------------------------------------------------- unified diff

@dataclass
class DiffRow:
    """One row of a side-by-side diff."""

    kind: str  # "hunk", "context", "change", "add", "del"
    left_no: int | None
    left: str
    right_no: int | None
    right: str


_HUNK_RE = re.compile(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def is_binary_diff(text: str) -> bool:
    return any(line.startswith("Binary files ") or line == "GIT binary patch"
               for line in text.splitlines())


def side_by_side(diff: str) -> list[DiffRow]:
    """Turn unified diff text into aligned left/right rows.

    A run of removed lines followed by a run of added lines is paired row by
    row as "change". Any leftover lines become plain "del" or "add" rows.
    """
    rows: list[DiffRow] = []
    dels: list[tuple[int, str]] = []
    adds: list[tuple[int, str]] = []
    ln = rn = 0
    in_hunk = False

    def flush() -> None:
        for i in range(max(len(dels), len(adds))):
            d = dels[i] if i < len(dels) else None
            a = adds[i] if i < len(adds) else None
            kind = "change" if d and a else ("del" if d else "add")
            rows.append(DiffRow(kind, d[0] if d else None, d[1] if d else "",
                                a[0] if a else None, a[1] if a else ""))
        dels.clear()
        adds.clear()

    for line in diff.split("\n"):
        if line.startswith("diff --git "):
            flush()
            in_hunk = False
            continue
        m = _HUNK_RE.match(line)
        if m:
            flush()
            ln, rn = int(m.group(1)), int(m.group(2))
            in_hunk = True
            rows.append(DiffRow("hunk", None, line, None, line))
            continue
        if not in_hunk or not line:
            continue
        tag, body = line[0], line[1:]
        if tag == "-":
            dels.append((ln, body))
            ln += 1
        elif tag == "+":
            adds.append((rn, body))
            rn += 1
        elif tag == " ":
            flush()
            rows.append(DiffRow("context", ln, body, rn, body))
            ln += 1
            rn += 1
        # "\ No newline at end of file" and anything else: ignore
    flush()
    return rows
