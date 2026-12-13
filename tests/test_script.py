"""The same script, run directly and through Snakemake."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from snakeshim import to_args

REPORT = Path(__file__).parent / "data" / "report.py"

EXPECTED = {
    "rows": ["a", "b", "c", "d"],
    "params": {"factor": 2.5, "label": "two words"},
    "label": "two words",
    "missing": "default",
    "outputs": ["json"],
    "threads": 2,
}

SNAKEFILE = """
import shlex
import sys

import snakeshim


rule all:
    input:
        "by_script.json",
        "by_shell.json",


rule by_script:
    input:
        table="table.txt",
        parts=["part1.txt", "part2.txt"],
    output:
        json="by_script.json",
    log:
        log="by_script.log",
    params:
        factor=2.5,
        label="two words",
    threads: 2
    script:
        "report.py"


rule by_shell:
    input:
        table="table.txt",
        parts=["part1.txt", "part2.txt"],
        script="report.py",
    output:
        json="by_shell.json",
    log:
        log="by_shell.log",
    params:
        arguments=lambda wildcards, input, output, threads: shlex.join(
            snakeshim.to_args(
                input={"table": input.table, "parts": input.parts},
                output={"json": output.json},
                params={"factor": 2.5, "label": "two words"},
                threads=threads,
            )
        ),
    threads: 2
    shell:
        "{sys.executable} {input.script} {params.arguments} --log log={log.log:q}"
"""


@pytest.fixture
def project(tmp_path: Path) -> Path:
    shutil.copy(REPORT, tmp_path / "report.py")
    (tmp_path / "table.txt").write_text("a\nb\n")
    (tmp_path / "part1.txt").write_text("c\n")
    (tmp_path / "part2.txt").write_text("d\n")
    return tmp_path


def test_by_hand(project: Path) -> None:
    arguments = to_args(
        input={"table": "table.txt", "parts": ["part1.txt", "part2.txt"]},
        output={"json": "by_hand.json"},
        params={"factor": 2.5, "label": "two words"},
        log={"log": "by_hand.log"},
        threads=2,
    )
    subprocess.run([sys.executable, "report.py", *arguments], cwd=project, check=True)
    assert json.loads((project / "by_hand.json").read_text()) == EXPECTED
    assert (project / "by_hand.log").read_text() == "4 rows\n"


def test_help_names_the_sections(project: Path) -> None:
    result = subprocess.run(
        [sys.executable, "report.py", "--help"], cwd=project, capture_output=True, text=True
    )
    assert result.returncode == 0
    for option in ("--input", "--output", "--params", "--wildcards", "--log", "--threads"):
        assert option in result.stdout


def test_missing_input_lists_the_available_ones(project: Path) -> None:
    result = subprocess.run(
        [sys.executable, "report.py", "--input", "tabel=table.txt"],
        cwd=project,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "snakemake.input has no 'table' (available: tabel)" in result.stderr


@pytest.mark.snakemake
def test_by_snakemake_script_and_shell(project: Path) -> None:
    """``script:`` hands the script Snakemake's object; the ``shell:`` rule uses the stand-in."""
    pytest.importorskip("snakemake")
    (project / "Snakefile").write_text(SNAKEFILE)
    # Ignore a developer's own Snakemake profile, which might send these jobs to a cluster
    env = {name: value for name, value in os.environ.items() if name != "SNAKEMAKE_PROFILE"}
    subprocess.run(
        [sys.executable, "-m", "snakemake", "--cores", "2", "--directory", str(project)],
        cwd=project,
        env=env,
        check=True,
    )
    for rule in ("by_script", "by_shell"):
        assert json.loads((project / f"{rule}.json").read_text()) == EXPECTED
        assert (project / f"{rule}.log").read_text() == "4 rows\n"
