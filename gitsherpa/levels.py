"""User levels (SPEC §3) and workflow steps (SPEC §4)."""

from __future__ import annotations

from enum import IntEnum


class Level(IntEnum):
    """User skill level. Higher value means less help text and fewer prompts."""

    BASECAMP = 1  # ELI5
    TREKKER = 2
    CLIMBER = 3
    SUMMIT = 4  # Expert

    @property
    def title(self) -> str:
        return self.name.capitalize()

    @property
    def help_key(self) -> str:
        return f"level.{int(self)}"


class Step(IntEnum):
    """The workflow rail. Values are the step numbers shown to the user."""

    GET_PROJECT = 1
    BRANCH = 2
    CHANGES = 3
    STAGE = 4
    COMMIT = 5
    SYNC = 6
    COMBINE = 7
    HISTORY = 8
    ADVANCED = 9  # the Advanced drawer, not a numbered rail step

    @property
    def help_key(self) -> str:
        return f"step.{int(self)}"


# Rail labels: the plain-language L1 wording from SPEC §4.
STEP_LABELS: dict[Step, str] = {
    Step.GET_PROJECT: "Get a project",
    Step.BRANCH: "Choose where to work",
    Step.CHANGES: "Make changes",
    Step.STAGE: "Pick what to save",
    Step.COMMIT: "Save a snapshot",
    Step.SYNC: "Share & update",
    Step.COMBINE: "Combine work",
    Step.HISTORY: "Look back & undo",
    Step.ADVANCED: "Advanced",
}

RAIL_STEPS: tuple[Step, ...] = tuple(s for s in Step if s is not Step.ADVANCED)
