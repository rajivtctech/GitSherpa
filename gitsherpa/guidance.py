"""Guided prompts (SPEC H-6): one banner describing the repository's situation.

`guidance()` is a pure function of the repository state and the user level,
so every situation can be tested without a window. Buttons name an intent;
the main window maps intents to actions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .git.parsers import Status
from .levels import Level


@dataclass
class Prompt:
    key: str  # situation id
    html: str
    buttons: list[tuple[str, str, str]] = field(default_factory=list)  # (label, help key, intent)
    severity: str = "warn"  # "warn" (amber) or "info" (blue)


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'s' if n != 1 else ''}"


def guidance(status: Status | None, operation: str | None, level: Level,
             subject: str = "", bisecting: bool = False) -> Prompt | None:
    if status is None:
        return None
    simple = level <= Level.TREKKER
    b = status.branch
    n_conf = len(status.conflicted)

    if operation in ("merge", "revert", "cherry-pick", "rebase"):
        what = {"merge": "combining work", "revert": "reversing a snapshot",
                "cherry-pick": "copying a snapshot", "rebase": "rebasing"}[operation]
        # The subject ("Merge branch 'main' of https://...") is shown on the step 7
        # page. In the banner it's only noise, unless it's short.
        detail = f" ({subject})" if subject and simple and len(subject) <= 40 else ""
        if n_conf:
            text = (f"<b>Clashing changes while {what}{detail}.</b> {_plural(n_conf, 'file')} "
                    "need you to choose what to keep. Go to step 7 to sort them out, or cancel "
                    "and go back to exactly how things were." if simple else
                    f"<b>{operation} in progress</b>: {n_conf} conflicted.")
            buttons = [("Resolve in step 7", "ui.guide_resolve", "goto_combine"),
                       ("Cancel and go back", "ui.banner_abort", "abort")]
        else:
            text = (f"<b>All clashes are sorted out.</b> Finish {what} in step 7 to save the "
                    "result." if simple else f"<b>{operation} in progress</b>: all resolved.")
            buttons = [("Finish in step 7", "ui.guide_resolve", "goto_combine"),
                       ("Cancel and go back", "ui.banner_abort", "abort")]
        return Prompt("operation", text, buttons)

    if bisecting:
        text = ("<b>Bisect in progress.</b> Test the checked-out snapshot, then mark it Good or "
                "Bad in Advanced → Bisect. End bisect when you're done." if simple else
                "<b>Bisecting</b>: mark good/bad in Advanced → Bisect.")
        return Prompt("bisect", text, [("Go to Bisect", "ui.guide_bisect", "goto_advanced")],
                      severity="info")

    if b.detached:
        text = ("<b>You're looking at an old snapshot, not working on a branch.</b> Anything you "
                "save here won't belong to a branch and can get lost. Start a new branch to keep "
                "it, or switch back to a branch." if simple else
                f"<b>Detached HEAD</b> at {(b.oid or '')[:7]}.")
        return Prompt("detached", text, [("Go to branches", "ui.guide_branches", "goto_branch")])

    if b.upstream and b.ahead and b.behind:
        text = (f"<b>You and the online copy both have new snapshots</b> ({b.ahead} yours, "
                f"{b.behind} online). Get the updates first, then share yours."
                if simple else f"<b>Diverged</b> from {b.upstream}: ↑{b.ahead} ↓{b.behind}.")
        return Prompt("diverged", text, [("Get updates", "action.sync.pull", "get_updates")],
                      severity="info")
    return None
