"""JSON specification format.

A specification file is a JSON object with an optional ``kind``
field: ``"mealy"`` (the default), ``"moore"``, or ``"efsm"``.

Mealy:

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

Moore: transitions carry no output; ``state_outputs`` maps every
state to its output.

    {
      "kind": "moore",
      "states": ["green", "red"],
      "initial": "green",
      "inputs": ["tick"],
      "outputs": ["green", "red"],
      "state_outputs": {"green": "green", "red": "red"},
      "transitions": [
        {"from": "green", "input": "tick", "to": "red"}
      ]
    }

EFSM: transitions range over abstract symbols, and ``partition``
maps each abstract symbol to its concrete representatives
(JSON scalars: strings, numbers, booleans, or null). The abstract
input alphabet is the set of partition keys.

    {
      "kind": "efsm",
      "states": ["locked", "open"],
      "initial": "locked",
      "outputs": ["denied", "granted"],
      "partition": {"correct": ["1234"], "wrong": ["0000", "9999"]},
      "transitions": [
        {"from": "locked", "input": "correct", "to": "open",
         "output": "granted"}
      ]
    }

All state, input, and output symbols are strings. Machines loaded
from JSON have string symbols; EFSM representatives keep their
JSON scalar types.
"""

from __future__ import annotations

import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from mealytest.abstraction import EfsmSpec, InputClass, InputPartition
from mealytest.errors import SpecFormatError
from mealytest.model import (
    MealyMachine,
    MooreMachine,
    MooreTransition,
    Transition,
    sorted_symbols,
)

_KINDS = ("mealy", "moore", "efsm")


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


def _as_object(data: object) -> dict[str, object]:
    if not isinstance(data, dict):
        raise SpecFormatError("specification must be a JSON object")
    return cast("dict[str, object]", data)


def spec_kind(data: object) -> str:
    """The specification kind declared by a parsed JSON value:
    "mealy" (default), "moore", or "efsm"."""
    obj = _as_object(data)
    kind = obj.get("kind", "mealy")
    if kind not in _KINDS:
        raise SpecFormatError(
            f"unknown specification kind {kind!r}; expected one of {_KINDS}"
        )
    return cast("str", kind)


def _require_keys(obj: Mapping[str, object], keys: tuple[str, ...]) -> None:
    for key in keys:
        if key not in obj:
            raise SpecFormatError(f"specification is missing {key!r}")


def _parse_transitions(
    obj: Mapping[str, object],
) -> list[dict[str, object]]:
    raw_transitions = obj["transitions"]
    if not isinstance(raw_transitions, list):
        raise SpecFormatError("transitions must be a list")
    entries: list[dict[str, object]] = []
    for index, raw in enumerate(cast("list[object]", raw_transitions)):
        if not isinstance(raw, dict):
            raise SpecFormatError(f"transitions[{index}] must be an object")
        entries.append(cast("dict[str, object]", raw))
    return entries


def _transition_field(
    entry: Mapping[str, object], index: int, key: str
) -> str:
    if key not in entry:
        raise SpecFormatError(f"transitions[{index}] is missing {key!r}")
    return _require_str(entry[key], f"transitions[{index}].{key}")


def machine_from_json(data: object) -> MealyMachine[str, str, str]:
    """Build a Mealy machine from a parsed JSON value."""
    obj = _as_object(data)
    kind = spec_kind(obj)
    if kind != "mealy":
        raise SpecFormatError(
            f"specification kind is {kind!r}, not 'mealy'; "
            "use load_any_spec for Moore and EFSM specifications"
        )
    _require_keys(obj, ("states", "initial", "inputs", "outputs", "transitions"))
    states = _require_str_list(obj["states"], "states")
    inputs = _require_str_list(obj["inputs"], "inputs")
    outputs = _require_str_list(obj["outputs"], "outputs")
    initial = _require_str(obj["initial"], "initial")
    transitions: list[Transition[str, str, str]] = []
    for index, entry in enumerate(_parse_transitions(obj)):
        transitions.append(
            Transition(
                source=_transition_field(entry, index, "from"),
                input=_transition_field(entry, index, "input"),
                target=_transition_field(entry, index, "to"),
                output=_transition_field(entry, index, "output"),
            )
        )
    return MealyMachine(
        states=frozenset(states),
        initial=initial,
        inputs=frozenset(inputs),
        outputs=frozenset(outputs),
        transitions=tuple(transitions),
    )


def moore_from_json(data: object) -> MooreMachine[str, str, str]:
    """Build a Moore machine from a parsed JSON value."""
    obj = _as_object(data)
    kind = spec_kind(obj)
    if kind != "moore":
        raise SpecFormatError(
            f"specification kind is {kind!r}, not 'moore'"
        )
    _require_keys(
        obj,
        ("states", "initial", "inputs", "outputs", "transitions", "state_outputs"),
    )
    states = _require_str_list(obj["states"], "states")
    inputs = _require_str_list(obj["inputs"], "inputs")
    outputs = _require_str_list(obj["outputs"], "outputs")
    initial = _require_str(obj["initial"], "initial")
    raw_state_outputs = obj["state_outputs"]
    if not isinstance(raw_state_outputs, dict):
        raise SpecFormatError("state_outputs must be an object")
    state_outputs: list[tuple[str, str]] = []
    for state, output in cast("dict[str, object]", raw_state_outputs).items():
        state_outputs.append(
            (state, _require_str(output, f"state_outputs[{state!r}]"))
        )
    transitions: list[MooreTransition[str, str]] = []
    for index, entry in enumerate(_parse_transitions(obj)):
        if "output" in entry:
            raise SpecFormatError(
                f"transitions[{index}] has an 'output' field; Moore "
                "outputs belong in state_outputs"
            )
        transitions.append(
            MooreTransition(
                source=_transition_field(entry, index, "from"),
                input=_transition_field(entry, index, "input"),
                target=_transition_field(entry, index, "to"),
            )
        )
    return MooreMachine(
        states=frozenset(states),
        initial=initial,
        inputs=frozenset(inputs),
        outputs=frozenset(outputs),
        transitions=tuple(transitions),
        state_outputs=tuple(state_outputs),
    )


def _require_representative(value: object, context: str) -> object:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise SpecFormatError(f"{context} must be a finite number")
        return value
    raise SpecFormatError(
        f"{context} must be a JSON scalar (string, number, boolean, "
        f"or null), got {value!r}"
    )


def efsm_from_json(data: object) -> EfsmSpec[str, str, object, str]:
    """Build an EFSM specification from a parsed JSON value."""
    obj = _as_object(data)
    kind = spec_kind(obj)
    if kind != "efsm":
        raise SpecFormatError(f"specification kind is {kind!r}, not 'efsm'")
    _require_keys(obj, ("states", "initial", "outputs", "transitions", "partition"))
    states = _require_str_list(obj["states"], "states")
    outputs = _require_str_list(obj["outputs"], "outputs")
    initial = _require_str(obj["initial"], "initial")
    raw_partition = obj["partition"]
    if not isinstance(raw_partition, dict) or not raw_partition:
        raise SpecFormatError("partition must be a non-empty object")
    classes: list[InputClass[str, object]] = []
    for symbol, raw_reps in cast("dict[str, object]", raw_partition).items():
        if not isinstance(raw_reps, list) or not raw_reps:
            raise SpecFormatError(
                f"partition[{symbol!r}] must be a non-empty list of "
                "representatives"
            )
        representatives = tuple(
            _require_representative(rep, f"partition[{symbol!r}]")
            for rep in cast("list[object]", raw_reps)
        )
        classes.append(InputClass(symbol=symbol, representatives=representatives))
    partition: InputPartition[str, object] = InputPartition(
        classes=tuple(classes)
    )
    if "inputs" in obj:
        declared = frozenset(_require_str_list(obj["inputs"], "inputs"))
        if declared != partition.symbols():
            raise SpecFormatError(
                "inputs do not match the partition keys"
            )
    transitions: list[Transition[str, str, str]] = []
    for index, entry in enumerate(_parse_transitions(obj)):
        transitions.append(
            Transition(
                source=_transition_field(entry, index, "from"),
                input=_transition_field(entry, index, "input"),
                target=_transition_field(entry, index, "to"),
                output=_transition_field(entry, index, "output"),
            )
        )
    machine = MealyMachine(
        states=frozenset(states),
        initial=initial,
        inputs=partition.symbols(),
        outputs=frozenset(outputs),
        transitions=tuple(transitions),
    )
    return EfsmSpec(partition=partition, machine=machine)


def any_spec_from_json(
    data: object,
) -> MealyMachine[str, str, str] | MooreMachine[str, str, str] | EfsmSpec[
    str, str, object, str
]:
    """Build a specification of any kind from a parsed JSON value."""
    kind = spec_kind(data)
    if kind == "moore":
        return moore_from_json(data)
    if kind == "efsm":
        return efsm_from_json(data)
    return machine_from_json(data)


def _load_json(path: str | Path) -> object:
    text = Path(path).read_text(encoding="utf-8")
    try:
        data: object = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SpecFormatError(f"invalid JSON in {path}: {exc}") from exc
    return data


def load_spec(path: str | Path) -> MealyMachine[str, str, str]:
    """Load a Mealy machine from a JSON specification file."""
    return machine_from_json(_load_json(path))


def load_any_spec(
    path: str | Path,
) -> MealyMachine[str, str, str] | MooreMachine[str, str, str] | EfsmSpec[
    str, str, object, str
]:
    """Load a specification of any kind from a JSON file."""
    return any_spec_from_json(_load_json(path))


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
    """Write a Mealy machine to a JSON specification file."""
    text = json.dumps(machine_to_json(machine, name=name), indent=2) + "\n"
    Path(path).write_text(text, encoding="utf-8")


def moore_to_json(
    machine: MooreMachine[str, str, str], name: str = ""
) -> Mapping[str, object]:
    """Serialize a Moore machine to the JSON spec structure."""
    transitions: list[dict[str, str]] = [
        {"from": tr.source, "input": tr.input, "to": tr.target}
        for tr in sorted(machine.transitions, key=lambda t: (t.source, t.input))
    ]
    data: dict[str, object] = {
        "kind": "moore",
        "states": list(sorted_symbols(machine.states)),
        "initial": machine.initial,
        "inputs": list(sorted_symbols(machine.inputs)),
        "outputs": list(sorted_symbols(machine.outputs)),
        "state_outputs": {
            state: machine.output_of(state)
            for state in sorted_symbols(machine.states)
        },
        "transitions": transitions,
    }
    if name:
        data = {"name": name, **data}
    return data


def efsm_to_json(
    spec: EfsmSpec[str, str, object, str], name: str = ""
) -> Mapping[str, object]:
    """Serialize an EFSM specification to the JSON spec structure.

    Representatives must be JSON scalars; non-scalar
    representatives raise SpecFormatError.
    """
    partition: dict[str, list[object]] = {}
    for cls in spec.partition.classes:
        partition[cls.symbol] = [
            _require_representative(rep, f"partition[{cls.symbol!r}]")
            for rep in cls.representatives
        ]
    transitions: list[dict[str, str]] = [
        {
            "from": tr.source,
            "input": tr.input,
            "to": tr.target,
            "output": tr.output,
        }
        for tr in sorted(
            spec.machine.transitions, key=lambda t: (t.source, t.input)
        )
    ]
    data: dict[str, object] = {
        "kind": "efsm",
        "states": list(sorted_symbols(spec.machine.states)),
        "initial": spec.machine.initial,
        "outputs": list(sorted_symbols(spec.machine.outputs)),
        "partition": partition,
        "transitions": transitions,
    }
    if name:
        data = {"name": name, **data}
    return data


def dump_any_spec(
    spec: MealyMachine[str, str, str]
    | MooreMachine[str, str, str]
    | EfsmSpec[str, str, object, str],
    path: str | Path,
    name: str = "",
) -> None:
    """Write a specification of any kind to a JSON file."""
    if isinstance(spec, MooreMachine):
        data = moore_to_json(spec, name=name)
    elif isinstance(spec, EfsmSpec):
        data = efsm_to_json(spec, name=name)
    else:
        data = machine_to_json(spec, name=name)
    text = json.dumps(data, indent=2) + "\n"
    Path(path).write_text(text, encoding="utf-8")
