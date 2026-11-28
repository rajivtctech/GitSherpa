"""Action registry (SPEC §8).

Every operation is one Action. The UI, help panel, confirmation card, command
log and the help-coverage test all read from the registry, so a feature can't
appear without its help text.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import Enum, IntEnum

from ..git.runner import format_command
from ..levels import Level, Step


class Effect(IntEnum):
    """What an action can change. Drives the confirmation policy (SPEC §3)."""

    READ_ONLY = 0  # changes nothing of the user's (view, diff, fetch)
    LOCAL = 1  # changes files, staging, local commits or branches
    SHARED = 2  # rewrites history or changes a remote


class Undo(Enum):
    """How the action can be reversed (SPEC S-4). Shown on the confirmation card."""

    NOT_NEEDED = "not_needed"  # read-only
    REVERSIBLE = "reversible"  # an ordinary git step undoes it
    SAFETY_REF = "safety_ref"  # GitSherpa saves a backup first (SPEC S-2)
    IRREVERSIBLE = "irreversible"  # e.g. once others may have fetched a push


UNDO_NOTES: dict[Undo, str] = {
    Undo.NOT_NEEDED: "",
    Undo.REVERSIBLE: "This can be undone.",
    Undo.SAFETY_REF: "GitSherpa saves a backup before doing this. Undo last action brings it back.",
    Undo.IRREVERSIBLE: "This cannot be fully undone once done.",
}

Builder = Callable[..., list[str]]


@dataclass(frozen=True)
class Action:
    id: str
    step: Step
    label: str
    min_level: Level = Level.BASECAMP
    effect: Effect = Effect.READ_ONLY
    destructive: bool = False
    undo: Undo = Undo.NOT_NEEDED
    builder: Builder | None = None  # None: app-level action with no git command
    example: Mapping[str, object] = field(default_factory=dict)

    @property
    def help_key(self) -> str:
        return f"action.{self.id}"

    @property
    def runs_git(self) -> bool:
        return self.builder is not None

    def argv(self, **params) -> list[str]:
        if self.builder is None:
            raise ValueError(f"{self.id} does not run a git command")
        return self.builder(**params)

    def preview(self, **params) -> str | None:
        """The command as the user would type it, using example values by default."""
        if self.builder is None:
            return None
        return format_command(self.argv(**(params or dict(self.example))))

    def visible_at(self, level: Level) -> bool:
        return level >= self.min_level

    def needs_confirmation(self, level: Level,
                           skipped: Iterable[str] = ()) -> bool:
        """Confirmation policy, SPEC §3 and S-1.

        L1: anything that changes anything. L2: history rewrites and remote changes.
        L3/L4: destructive actions only. A destructive action's prompt can be
        switched off only at L4; a non-destructive one from L3 up (H-4).
        """
        skipped = set(skipped)
        if self.destructive:
            return not (level >= Level.SUMMIT and self.id in skipped)
        if level >= Level.CLIMBER and self.id in skipped:
            return False
        if level == Level.BASECAMP:
            return self.effect > Effect.READ_ONLY
        if level == Level.TREKKER:
            return self.effect >= Effect.SHARED
        return False


class RegistryError(ValueError):
    pass


class ActionRegistry:
    def __init__(self) -> None:
        self._actions: dict[str, Action] = {}

    def register(self, action: Action) -> Action:
        if action.id in self._actions:
            raise RegistryError(f"duplicate action id {action.id!r}")
        if action.effect is Effect.READ_ONLY and action.undo is not Undo.NOT_NEEDED:
            raise RegistryError(f"{action.id}: a read-only action has nothing to undo")
        if action.effect is not Effect.READ_ONLY and action.undo is Undo.NOT_NEEDED:
            raise RegistryError(f"{action.id}: an action that changes things needs an undo class")
        if action.destructive and action.undo not in (Undo.SAFETY_REF, Undo.IRREVERSIBLE):
            raise RegistryError(
                f"{action.id}: a destructive action must take a safety ref or be marked irreversible")
        if action.builder is not None:
            argv = action.argv(**dict(action.example))
            if "--force" in argv:
                raise RegistryError(f"{action.id}: use --force-with-lease, never --force (SPEC S-3)")
        self._actions[action.id] = action
        return action

    def get(self, action_id: str) -> Action:
        return self._actions[action_id]

    def __contains__(self, action_id: str) -> bool:
        return action_id in self._actions

    def __iter__(self):
        return iter(self._actions.values())

    def __len__(self) -> int:
        return len(self._actions)

    def for_step(self, step: Step, level: Level | None = None) -> list[Action]:
        return [a for a in self._actions.values()
                if a.step is step and (level is None or a.visible_at(level))]


_default: ActionRegistry | None = None


def default_registry() -> ActionRegistry:
    """The application's registry, with the core actions registered."""
    global _default
    if _default is None:
        from .advanced import register_advanced
        from .core import register_core

        reg = ActionRegistry()
        register_core(reg)
        register_advanced(reg)
        _default = reg
    return _default
