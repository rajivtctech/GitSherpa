"""Undo last action (SPEC S-4).

Before an undoable action, the executor records a RepoSnapshot (HEAD, branch)
and, for index operations, the whole index as a tree object (`git write-tree`).
After it succeeds, it records the snapshot again. To undo, the current state
must still match the recorded "after" state. Otherwise something else has
happened since, and undo refuses rather than guess.

Each action id maps to a planner that returns the git commands that reverse
it, or raises NotUndoable with a plain-language reason.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .git.runner import GitResult
from .safety import BACKUP_PREFIX

RunSync = Callable[[list[str]], GitResult]


@dataclass(frozen=True)
class RepoSnapshot:
    head: str | None  # commit id, None before the first commit
    branch: str | None  # None when detached


def snapshot(run: RunSync) -> RepoSnapshot:
    head = run(["rev-parse", "-q", "--verify", "HEAD"])
    br = run(["symbolic-ref", "-q", "--short", "HEAD"])
    return RepoSnapshot(head.out.strip() if head.ok else None,
                        br.out.strip() if br.ok else None)


def index_tree(run: RunSync) -> str | None:
    """The index as a tree object, or None (for example during a conflict)."""
    r = run(["write-tree"])
    return r.out.strip() if r.ok else None


@dataclass
class UndoEntry:
    action_id: str
    label: str
    params: dict
    before: RepoSnapshot
    after: RepoSnapshot | None = None
    index_tree: str | None = None
    backup: str | None = None  # safety ref or backup folder
    extra: dict = field(default_factory=dict)  # e.g. a deleted branch's commit id


class NotUndoable(Exception):
    """The reason is shown to the user as written."""


class StateChanged(NotUndoable):
    """The repository moved on since the action. The entry stays on the stack."""


@dataclass
class UndoPlan:
    description: str
    steps: list[list[str]]
    needs_backup: bool = False  # back up the working tree before running the steps


def _paths(params: dict) -> list[str]:
    p = params.get("paths", ())
    return [p] if isinstance(p, str) else list(p)


def _restore_index(e: UndoEntry) -> UndoPlan:
    if not e.index_tree:
        raise NotUndoable("GitSherpa couldn't record the picked files before this action.")
    return UndoPlan(f"Put the \"ready to save\" list back as it was before \"{e.label}\".",
                    [["read-tree", e.index_tree]])


def _reset_to_before(e: UndoEntry, what: str) -> UndoPlan:
    if e.before.head is None:
        # The first commit: remove the branch pointer, so the repository is
        # back to "no snapshots yet". Files and staging are untouched.
        ref = f"refs/heads/{e.before.branch or 'main'}"
        return UndoPlan(f"Remove the first snapshot ({what}). Your files stay as they are, "
                        "still picked for saving.", [["update-ref", "-d", ref]])
    return UndoPlan(f"Take back {what}. Your files stay as they are, still picked for saving.",
                    [["reset", "--soft", e.before.head]])


def _switch_back(e: UndoEntry) -> list[str]:
    if e.before.branch:
        return ["switch", e.before.branch]
    return ["switch", "--detach", e.before.head or "HEAD"]


def plan_undo(e: UndoEntry, current: RepoSnapshot) -> UndoPlan:
    if e.after is not None and current != e.after:
        raise StateChanged("The project has changed since then (perhaps in another program), so "
                          "undoing now could lose work. Use \"Look back & undo\" instead.")
    a = e.action_id
    if a in ("stage.add", "stage.unstage", "stage.all", "stage.hunk", "stage.unstage_hunk"):
        return _restore_index(e)
    if a in ("rebase.onto", "rebase.interactive", "history.cherry_pick"):
        return UndoPlan(f"Move your branch back to where it was before \"{e.label}\". "
                        "Unsaved changes are kept.", [["reset", "--keep", e.before.head or "HEAD"]])
    if a in ("rebase.continue", "rebase.skip", "cherry.continue"):
        raise NotUndoable("To go back past a finished rebase or copy, use Advanced → Recent "
                          "positions: create a branch at the entry before it, or move there.")
    if a == "history.reset_soft":
        return UndoPlan("Move the branch back to where it was.", [["reset", "--soft", e.before.head]])
    if a == "history.reset_mixed":
        steps = [["reset", "--soft", e.before.head]]
        if e.index_tree:
            steps.append(["read-tree", e.index_tree])
        return UndoPlan("Move the branch back and restore what was staged.", steps)
    if a == "history.reset_hard":
        steps = [["reset", "--hard", e.before.head]]
        if e.backup and e.backup.startswith(BACKUP_PREFIX):
            # The backup is a stash-like commit, so `stash apply` can restore it.
            steps.append(["stash", "apply", "--index", e.backup])
        return UndoPlan("Move the branch back and restore the discarded changes.", steps)
    if a == "reflog.branch_here":
        return UndoPlan(f"Remove branch '{e.params['name']}'.", [["branch", "-D", e.params["name"]]])
    if a == "remote.add":
        return UndoPlan(f"Remove remote '{e.params['name']}'.", [["remote", "remove", e.params["name"]]])
    if a == "remote.rename":
        return UndoPlan("Rename it back.", [["remote", "rename", e.params["new"], e.params["old"]]])
    if a == "remote.remove":
        url = e.extra.get("url")
        if not url:
            raise NotUndoable("GitSherpa didn't record the remote's URL.")
        return UndoPlan(f"Re-add remote '{e.params['name']}'.", [["remote", "add", e.params["name"], url]])
    if a == "remote.set_url":
        url = e.extra.get("url")
        if not url:
            raise NotUndoable("GitSherpa didn't record the old URL.")
        return UndoPlan("Put the old URL back.", [["remote", "set-url", e.params["name"], url]])
    if a in ("config.set", "config.unset"):
        old = e.extra.get("old")
        scope, key = e.params["scope"], e.params["key"]
        if old is None:
            if a == "config.unset":
                raise NotUndoable("There was no value to restore.")
            return UndoPlan(f"Remove {key} again.", [["config", scope, "--unset", key]])
        return UndoPlan(f"Set {key} back to its old value.", [["config", scope, key, old]])
    if a.startswith("bisect."):
        raise NotUndoable("Bisect steps aren't undone one by one. \"End bisect\" returns you to "
                          "where you started.")
    if a == "worktree.add":
        return UndoPlan("Remove the new worktree folder.", [["worktree", "remove", e.params["path"]]])
    if a in ("worktree.remove", "submodule.add", "submodule.update"):
        raise NotUndoable(f"\"{e.label}\" can't be undone automatically.")
    if a == "gitignore.save":
        raise NotUndoable(".gitignore is an ordinary file: edit it again, or throw away its "
                          "changes in step 3.")
    if a == "raw.command":
        raise NotUndoable("Commands typed in the command box can't be undone automatically. "
                          "The reflog (Advanced → Recent positions) is your safety net.")
    if a in ("conflict.keep_mine", "conflict.keep_theirs", "conflict.mark_resolved"):
        paths = _paths(e.params)
        if e.params.get("remove"):
            raise NotUndoable("The file was removed to settle the clash. Use \"Cancel and go "
                              "back\" to start the combination again.")
        # checkout -m rebuilds the conflicted file, markers and all, from the
        # three versions git keeps while a merge is in progress.
        return UndoPlan("Bring back the clash in " + ", ".join(paths) + " so you can choose again.",
                        [["checkout", "-m", "--", *paths]])
    if a in ("merge.continue", "history.revert_continue"):
        return _reset_to_before(e, "the combining snapshot (the files stay combined)")
    if a == "stash.save":
        return UndoPlan("Bring back the changes you put aside.", [["stash", "pop"]])
    if a == "stash.drop":
        oid = e.extra.get("oid")
        if not oid:
            raise NotUndoable("GitSherpa didn't record the deleted entry.")
        return UndoPlan("Put the deleted entry back on the shelf.",
                        [["stash", "store", "-m", e.extra.get("message") or "restored", oid]])
    if a in ("stash.apply", "stash.pop"):
        raise NotUndoable("Bringing changes back can't be reversed automatically. To set them "
                          "aside again, use \"Put changes aside\". Throwing them away "
                          "(step 3) also keeps a backup.")
    if a == "tag.create":
        return UndoPlan(f"Remove the label '{e.params['name']}'.", [["tag", "-d", e.params["name"]]])
    if a == "tag.delete":
        oid = e.extra.get("oid")
        if not oid:
            raise NotUndoable("GitSherpa didn't record where the label pointed.")
        return UndoPlan(f"Bring back the label '{e.params['name']}'.",
                        [["update-ref", f"refs/tags/{e.params['name']}", oid]])
    if a == "commit.create":
        return _reset_to_before(e, f"the snapshot \"{e.params.get('message', '').splitlines()[0]}\"")
    if a == "commit.amend":
        return _reset_to_before(e, "the fix to the last snapshot (the original comes back)")
    if a == "changes.discard":
        paths = _paths(e.params)
        if not e.backup:
            raise NotUndoable("There was nothing to back up, so nothing was lost.")
        if e.backup.startswith(BACKUP_PREFIX):
            return UndoPlan("Bring back the changes you threw away in: " + ", ".join(paths),
                            [["restore", f"--source={e.backup}", "--worktree", "--", *paths]],
                            needs_backup=True)
        raise NotUndoable(f"Your changes were backed up to the folder {e.backup}. "
                          "Copy the files back from there.")
    if a == "branch.create":
        name = e.params["name"]
        if e.before.head is None:  # before the first commit, "create" just renamed the branch
            return UndoPlan(f"Go back to branch '{e.before.branch}'.",
                            [["symbolic-ref", "HEAD", f"refs/heads/{e.before.branch}"]])
        return UndoPlan(f"Go back to where you were and remove the new branch '{name}'.",
                        [_switch_back(e), ["branch", "-D", name]])
    if a == "branch.switch":
        return UndoPlan("Switch back to " + (f"'{e.before.branch}'." if e.before.branch
                                             else "the snapshot you were looking at."),
                        [_switch_back(e)])
    if a == "branch.rename":
        return UndoPlan(f"Rename '{e.params['new']}' back to '{e.params['old']}'.",
                        [["branch", "-m", e.params["new"], e.params["old"]]])
    if a == "branch.delete":
        oid = e.extra.get("oid")
        if not oid:
            raise NotUndoable("GitSherpa didn't record where the branch pointed.")
        return UndoPlan(f"Bring back branch '{e.params['name']}'.",
                        [["branch", e.params["name"], oid]])
    if a in ("sync.pull", "sync.pull_unrelated", "history.revert", "merge.branch"):
        if e.before.head is None:
            raise NotUndoable("There was no earlier snapshot to go back to.")
        # --keep moves the branch back but refuses if that would overwrite
        # uncommitted changes, so nothing unsaved is ever lost.
        return UndoPlan("Move your branch back to where it was before \"" + e.label + "\". "
                        "Your unsaved changes are kept.", [["reset", "--keep", e.before.head]])
    if a == "remote.connect":
        return UndoPlan(f"Disconnect from the online copy '{e.params.get('name', 'origin')}'.",
                        [["remote", "remove", e.params.get("name", "origin")]])
    if a in ("sync.push", "sync.publish", "tag.push"):
        raise NotUndoable("Sharing can't be taken back: other people may already have the "
                          "snapshots. To cancel a change, use \"Reverse a snapshot\" in step 8 "
                          "and share that.")
    if a == "changes.trash_new":
        raise NotUndoable("The file is in your computer's trash. Restore it from there.")
    if a == "repo.init" or a == "repo.clone":
        raise NotUndoable("To undo this, delete the project's hidden .git folder (or the "
                          "copied folder) yourself.")
    raise NotUndoable(f"\"{e.label}\" can't be undone automatically.")


# Actions the executor records for undo (others are read-only or app-level).
UNDOABLE_BARRIERS = {"sync.push", "sync.publish", "tag.push", "changes.trash_new",
                     "repo.init", "repo.clone", "gitignore.save", "raw.command"}
INDEX_ACTIONS = {"stage.add", "stage.unstage", "stage.all", "stage.hunk", "stage.unstage_hunk",
                 "history.reset_mixed"}
