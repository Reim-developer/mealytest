"""Exception hierarchy for mealytest."""

from __future__ import annotations


class MealytestError(Exception):
    """Base class for all mealytest errors."""


class InvalidMachineError(MealytestError):
    """A machine definition is structurally invalid."""


class NondeterminismError(InvalidMachineError):
    """Two transitions share the same (state, input) pair."""


class IncompleteMachineError(InvalidMachineError):
    """A machine lacks transitions for some (state, input) pairs."""

    def __init__(self, missing: tuple[tuple[object, object], ...]) -> None:
        self.missing = missing
        rendered = ", ".join(f"({s!r}, {i!r})" for s, i in missing)
        super().__init__(f"machine is incomplete; missing transitions: {rendered}")


class NonMinimalMachineError(InvalidMachineError):
    """A machine has behaviorally equivalent states."""

    def __init__(self, groups: tuple[tuple[object, ...], ...]) -> None:
        self.groups = groups
        rendered = "; ".join(
            "{" + ", ".join(repr(s) for s in group) + "}" for group in groups
        )
        super().__init__(
            "machine is not minimal; equivalent state groups: "
            f"{rendered}. Call minimize() or merge the states."
        )


class UnreachableStateError(InvalidMachineError):
    """A machine has states unreachable from the initial state."""

    def __init__(self, states: tuple[object, ...]) -> None:
        self.states = states
        rendered = ", ".join(repr(s) for s in states)
        super().__init__(
            f"states unreachable from the initial state: {rendered}. "
            "Call prune_unreachable() or remove them."
        )


class SpecFormatError(MealytestError):
    """A JSON specification file is malformed."""


class EmissionError(MealytestError):
    """A test suite cannot be emitted in the requested form."""
