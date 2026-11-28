"""Advanced actions, SPEC §6.2 (F-20 to F-27). Climber (L3) and Summit (L4)."""

from __future__ import annotations

from ..levels import Level, Step

from .registry import Action, ActionRegistry, Effect, Undo

L3, L4 = Level.CLIMBER, Level.SUMMIT
C, S = Step.COMBINE, Step.STAGE

ADVANCED_ACTIONS: list[Action] = [
    # F-20 hunk / line staging. The patch arrives on stdin; --recount lets git
    # recompute hunk line counts after unselected lines are removed.
    Action("stage.hunk", S, "Stage selected lines", L3, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda: ["apply", "--cached", "--recount", "-"]),
    Action("stage.unstage_hunk", S, "Unstage selected lines", L3, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda: ["apply", "--cached", "--reverse", "--recount", "-"]),

    # F-21 rebase.
    Action("rebase.onto", C, "Rebase onto", L3, Effect.SHARED, undo=Undo.REVERSIBLE,
           builder=lambda upstream: ["rebase", upstream], example={"upstream": "<branch>"}),
    Action("rebase.continue", C, "Continue rebase", L3, Effect.SHARED, undo=Undo.REVERSIBLE,
           builder=lambda: ["rebase", "--continue"]),
    Action("rebase.skip", C, "Skip this snapshot", L3, Effect.SHARED, undo=Undo.REVERSIBLE,
           builder=lambda: ["rebase", "--skip"]),
    Action("rebase.abort", C, "Abort rebase", L3, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda: ["rebase", "--abort"]),
    Action("rebase.interactive", Step.HISTORY, "Rewrite history after this…", L4, Effect.SHARED,
           undo=Undo.REVERSIBLE,
           builder=lambda base: ["rebase", "-i", base], example={"base": "<commit>"}),

    # F-22 cherry-pick, reset, reflog.
    Action("history.cherry_pick", Step.HISTORY, "Copy this snapshot here", L3, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda commit: ["cherry-pick", commit], example={"commit": "<commit>"}),
    Action("cherry.continue", C, "Finish copying", L3, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda: ["cherry-pick", "--continue"]),
    Action("cherry.abort", C, "Cancel copying", L3, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda: ["cherry-pick", "--abort"]),
    Action("history.reset_soft", Step.HISTORY, "Move branch here (keep everything staged)", L3,
           Effect.SHARED, undo=Undo.REVERSIBLE,
           builder=lambda commit: ["reset", "--soft", commit], example={"commit": "<commit>"}),
    Action("history.reset_mixed", Step.HISTORY, "Move branch here (keep changes, unstaged)", L3,
           Effect.SHARED, undo=Undo.REVERSIBLE,
           builder=lambda commit: ["reset", "--mixed", commit], example={"commit": "<commit>"}),
    Action("history.reset_hard", Step.HISTORY, "Move branch here (discard changes)", L3,
           Effect.SHARED, destructive=True, undo=Undo.SAFETY_REF,
           builder=lambda commit: ["reset", "--hard", commit], example={"commit": "<commit>"}),
    Action("reflog.branch_here", Step.ADVANCED, "Create a branch here", L3, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda name, commit: ["branch", name, commit],
           example={"name": "<branch>", "commit": "<commit>"}),

    # F-23 remotes.
    Action("remote.add", Step.SYNC, "Add remote", L3, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda name, url: ["remote", "add", name, url],
           example={"name": "<name>", "url": "<url>"}),
    Action("remote.rename", Step.SYNC, "Rename remote", L3, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda old, new: ["remote", "rename", old, new],
           example={"old": "<name>", "new": "<new-name>"}),
    Action("remote.remove", Step.SYNC, "Remove remote", L3, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda name: ["remote", "remove", name], example={"name": "<name>"}),
    Action("remote.set_url", Step.SYNC, "Change remote URL", L3, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda name, url: ["remote", "set-url", name, url],
           example={"name": "<name>", "url": "<url>"}),

    # F-24 bisect.
    Action("bisect.start", Step.ADVANCED, "Start bisect", L4, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda bad, good: ["bisect", "start", bad, good],
           example={"bad": "HEAD", "good": "<commit>"}),
    Action("bisect.good", Step.ADVANCED, "Good", L4, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda: ["bisect", "good"]),
    Action("bisect.bad", Step.ADVANCED, "Bad", L4, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda: ["bisect", "bad"]),
    Action("bisect.skip", Step.ADVANCED, "Skip", L4, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda: ["bisect", "skip"]),
    Action("bisect.reset", Step.ADVANCED, "End bisect", L4, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda: ["bisect", "reset"]),

    # F-25 worktrees and submodules.
    Action("worktree.add", Step.ADVANCED, "Add worktree", L4, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda path, branch, new=False: (["worktree", "add", "-b", branch, path] if new
                                                    else ["worktree", "add", path, branch]),
           example={"path": "<folder>", "branch": "<branch>"}),
    Action("worktree.remove", Step.ADVANCED, "Remove worktree", L4, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda path: ["worktree", "remove", path], example={"path": "<folder>"}),
    Action("submodule.add", Step.ADVANCED, "Add submodule", L4, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda url, path: ["submodule", "add", url, path],
           example={"url": "<url>", "path": "<folder>"}),
    Action("submodule.update", Step.ADVANCED, "Update submodules", L4, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda: ["submodule", "update", "--init", "--recursive", "--progress"]),

    # F-26 .gitignore and config.
    Action("gitignore.save", Step.ADVANCED, "Save .gitignore", L3, Effect.LOCAL,
           undo=Undo.REVERSIBLE),
    Action("config.set", Step.ADVANCED, "Set setting", L3, Effect.LOCAL, undo=Undo.REVERSIBLE,
           builder=lambda scope, key, value: ["config", scope, key, value],
           example={"scope": "--local", "key": "<key>", "value": "<value>"}),
    Action("config.unset", Step.ADVANCED, "Remove setting", L3, Effect.LOCAL,
           undo=Undo.REVERSIBLE,
           builder=lambda scope, key: ["config", scope, "--unset", key],
           example={"scope": "--local", "key": "<key>"}),

    # F-27 raw command box. Experts only. Treated as able to change anything.
    Action("raw.command", Step.ADVANCED, "Run command", L4, Effect.SHARED,
           undo=Undo.IRREVERSIBLE,
           builder=lambda args: list(args), example={"args": ["<command>"]}),
]


def register_advanced(registry: ActionRegistry) -> None:
    for action in ADVANCED_ACTIONS:
        registry.register(action)


__all__ = ["ADVANCED_ACTIONS", "register_advanced"]
