"""JSON specification format.

A specification file is a JSON object:

    {
      "name": "vending-machine",
      "states": ["idle", "paid"],
      "initial": "idle",
      "inputs": ["coin", "select"],
      "outputs": ["none", "vend"],
      "transitions": [
        {"from": "idle", "input": "coin", "to": "paid", "output": "none"}
      ]
    }

All symbols are strings. Machines loaded from JSON have type
MealyMachine[str, str, str].
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from mealytest.errors import SpecFormatError
from mealytest.model import MealyMachine, Transition, sorted_symbols


def _require_str(value: object, context: str) -> str:
    if not isinstance(value, str):
        raise SpecFormatError(f"{context} must be a string, got {value!r}")
    return value


def _require_str_list(value: object, context: str) -> list[str]:
    if not isinstance(value, list):
        raise SpecFormatError(f"{context} must be a list of strings")
    result: list[str] = []
    for item in cast("list[object]", value):
        result.append(_require_str(item, context))
    return result


def machine_from_json(data: object) -> MealyMachine[str, str, str]:
    """Build a machine from a parsed JSON value."""
    if not isinstance(data, dict):
        raise SpecFormatError("specification must be a JSON object")
    obj = cast("dict[str, object]", data)
    for key in ("states", "initial", "inputs", "outputs", "transitions"):
        if key not in obj:
            raise SpecFormatError(f"specification is missing {key!r}")
    states = _require_str_list(obj["states"], "states")
    inputs = _require_str_list(obj["inputs"], "inputs")
    outputs = _require_str_list(obj["outputs"], "outputs")
    initial = _require_str(obj["initial"], "initial")
    raw_transitions = obj["transitions"]
    if not isinstance(raw_transitions, list):
        raise SpecFormatError("transitions must be a list")
    transitions: list[Transition[str, str, str]] = []
    for index, raw in enumerate(cast("list[object]", raw_transitions)):
        if not isinstance(raw, dict):
            raise SpecFormatError(f"transitions[{index}] must be an object")
        entry = cast("dict[str, object]", raw)
        for key in ("from", "input", "to", "output"):
            if key not in entry:
                raise SpecFormatError(f"transitions[{index}] is missing {key!r}")
        transitions.append(
            Transition(
                source=_require_str(entry["from"], f"transitions[{index}].from"),
                input=_require_str(entry["input"], f"transitions[{index}].input"),
                target=_require_str(entry["to"], f"transitions[{index}].to"),
                output=_require_str(entry["output"], f"transitions[{index}].output"),
            )
        )
    return MealyMachine(
        states=frozenset(states),
        initial=initial,
        inputs=frozenset(inputs),
        outputs=frozenset(outputs),
        transitions=tuple(transitions),
    )


def load_spec(path: str | Path) -> MealyMachine[str, str, str]:
    """Load a machine from a JSON specification file."""
    text = Path(path).read_text(encoding="utf-8")
    try:
        data: object = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SpecFormatError(f"invalid JSON in {path}: {exc}") from exc
    return machine_from_json(data)


def machine_to_json(
    machine: MealyMachine[str, str, str], name: str = ""
) -> Mapping[str, object]:
    """Serialize a string-symbol machine to the JSON spec structure."""
    transitions: list[dict[str, str]] = [
        {
            "from": tr.source,
            "input": tr.input,
            "to": tr.target,
            "output": tr.output,
        }
        for tr in sorted(
            machine.transitions, key=lambda t: (t.source, t.input)
        )
    ]
    data: dict[str, object] = {
        "states": list(sorted_symbols(machine.states)),
        "initial": machine.initial,
        "inputs": list(sorted_symbols(machine.inputs)),
        "outputs": list(sorted_symbols(machine.outputs)),
        "transitions": transitions,
    }
    if name:
        data = {"name": name, **data}
    return data


def dump_spec(
    machine: MealyMachine[str, str, str], path: str | Path, name: str = ""
) -> None:
    """Write a machine to a JSON specification file."""
    text = json.dumps(machine_to_json(machine, name=name), indent=2) + "\n"
    Path(path).write_text(text, encoding="utf-8")
