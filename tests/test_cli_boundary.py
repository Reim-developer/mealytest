"""CLI import-boundary tests.

The library must be usable without the CLI: importing mealytest
(and using the core API) must not import mealytest.cli. The CLI
is a separate entry point over the same package; its module is
loaded only when the console script runs.
"""

from __future__ import annotations

import subprocess
import sys


def _run(code: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def test_import_mealytest_does_not_import_cli() -> None:
    result = _run(
        "import sys\n"
        "import mealytest\n"
        "assert 'mealytest.cli' not in sys.modules, 'cli imported by package'\n"
        "assert 'mealytest.pytest_plugin' not in sys.modules\n"
    )
    assert result.returncode == 0, result.stderr


def test_core_api_use_does_not_import_cli() -> None:
    result = _run(
        "import sys\n"
        "from mealytest import (\n"
        "    MachineAdapter,\n"
        "    MachineBuilder,\n"
        "    MooreMachineAdapter,\n"
        "    MooreMachineBuilder,\n"
        "    run_suite,\n"
        "    wp_method_suite,\n"
        ")\n"
        "builder = MachineBuilder('idle')\n"
        "builder.add_transition('idle', 'coin', 'paid', 'none')\n"
        "builder.add_transition('idle', 'select', 'idle', 'none')\n"
        "builder.add_transition('paid', 'coin', 'paid', 'none')\n"
        "builder.add_transition('paid', 'select', 'idle', 'vend')\n"
        "spec = builder.build()\n"
        "assert run_suite(wp_method_suite(spec, 1), MachineAdapter(spec)).passed\n"
        "moore = MooreMachineBuilder('A', '0')\n"
        "moore.add_state('B', '1')\n"
        "moore.add_transition('A', 'x', 'B')\n"
        "moore.add_transition('B', 'x', 'A')\n"
        "mspec = moore.build()\n"
        "assert run_suite(wp_method_suite(mspec, 1), MooreMachineAdapter(mspec)).passed\n"
        "assert 'mealytest.cli' not in sys.modules, 'cli imported by core API'\n"
    )
    assert result.returncode == 0, result.stderr
