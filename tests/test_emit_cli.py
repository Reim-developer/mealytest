"""JSON spec IO, pytest emission, and CLI tests."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from corpus import pin_lock, vending_machine
from mealytest import (
    EmissionError,
    SpecFormatError,
    dump_spec,
    emit_pytest,
    equivalent,
    load_spec,
    wp_method_suite,
)
from mealytest.cli import main
from mealytest.spec_io import machine_from_json


def test_spec_roundtrip(tmp_path: Path) -> None:
    machine = pin_lock()
    path = tmp_path / "pin.json"
    dump_spec(machine, path, name="pin-lock")
    loaded = load_spec(path)
    assert equivalent(machine, loaded)


def test_spec_malformed() -> None:
    with pytest.raises(SpecFormatError):
        machine_from_json({"states": []})
    with pytest.raises(SpecFormatError):
        machine_from_json("not an object")
    with pytest.raises(SpecFormatError):
        machine_from_json(
            {
                "states": ["s"],
                "initial": "s",
                "inputs": ["a"],
                "outputs": ["x"],
                "transitions": [{"from": "s", "input": "a", "to": "s"}],
            }
        )


def test_emit_pytest_runs(tmp_path: Path) -> None:
    machine = vending_machine()
    suite = wp_method_suite(machine, 1)
    text = emit_pytest(suite, "vending_impl:make_adapter", "vending")
    (tmp_path / "test_vending_conformance.py").write_text(text, encoding="utf-8")
    (tmp_path / "vending_impl.py").write_text(
        "class Vending:\n"
        "    def __init__(self):\n"
        "        self.state = 'idle'\n"
        "    def reset(self):\n"
        "        self.state = 'idle'\n"
        "    def step(self, symbol):\n"
        "        table = {\n"
        "            ('idle', 'coin'): ('paid', 'none'),\n"
        "            ('idle', 'select'): ('idle', 'none'),\n"
        "            ('idle', 'refund'): ('idle', 'none'),\n"
        "            ('paid', 'coin'): ('paid', 'none'),\n"
        "            ('paid', 'select'): ('idle', 'vend'),\n"
        "            ('paid', 'refund'): ('idle', 'change'),\n"
        "        }\n"
        "        self.state, out = table[(self.state, symbol)]\n"
        "        return out\n"
        "\n"
        "def make_adapter():\n"
        "    return Vending()\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "test_vending_conformance.py"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_emit_pytest_rejects_bad_factory() -> None:
    suite = wp_method_suite(vending_machine(), 0)
    with pytest.raises(EmissionError):
        emit_pytest(suite, "no-colon-here")


def test_cli_check_and_mutants(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "pin.json"
    dump_spec(pin_lock(), path, name="pin-lock")
    assert main(["check", str(path)]) == 0
    out = capsys.readouterr().out
    assert "verdict: OK" in out
    assert main(["mutants", str(path), "--k", "1"]) == 0
    out = capsys.readouterr().out
    assert "kill rate: 1.0000" in out


def test_cli_generate(tmp_path: Path) -> None:
    path = tmp_path / "vending.json"
    dump_spec(vending_machine(), path)
    out_path = tmp_path / "test_gen.py"
    code = main(
        [
            "generate",
            str(path),
            "--adapter",
            "impl:make",
            "--k",
            "1",
            "-o",
            str(out_path),
        ]
    )
    assert code == 0
    text = out_path.read_text(encoding="utf-8")
    assert "test_conformance" in text
    assert "CASES" in text


def test_cli_check_rejects_incomplete(tmp_path: Path) -> None:
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "states": ["s", "t"],
                "initial": "s",
                "inputs": ["a"],
                "outputs": ["x"],
                "transitions": [
                    {"from": "s", "input": "a", "to": "s", "output": "x"}
                ],
            }
        ),
        encoding="utf-8",
    )
    assert main(["check", str(path)]) == 1
