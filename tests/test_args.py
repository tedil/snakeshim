"""Parsing the command line with ``from_args`` and encoding it with ``to_args``."""

from __future__ import annotations

from typing import Any

import pytest

from snakeshim import from_args, to_args


def test_sections_and_threads() -> None:
    snakemake = from_args(
        [
            "--input",
            "vcf=calls.vcf.gz",
            "bed=genes.bed",
            "--output",
            "tsv=calls.tsv",
            "--params",
            "min_af=0.05",
            "--wildcards",
            "sample=P001",
            "--log",
            "log=run.log",
            "--threads",
            "4",
        ]
    )
    assert dict(snakemake.input) == {"vcf": "calls.vcf.gz", "bed": "genes.bed"}
    assert dict(snakemake.output) == {"tsv": "calls.tsv"}
    assert dict(snakemake.params) == {"min_af": 0.05}
    assert dict(snakemake.wildcards) == {"sample": "P001"}
    assert dict(snakemake.log) == {"log": "run.log"}
    assert snakemake.threads == 4


def test_no_arguments() -> None:
    snakemake = from_args([])
    assert not snakemake.input
    assert snakemake.threads == 1


def test_section_may_repeat() -> None:
    snakemake = from_args(["--input", "a=1.txt", "--threads", "2", "--input", "b=2.txt"])
    assert dict(snakemake.input) == {"a": "1.txt", "b": "2.txt"}


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("0.05", 0.05),
        ("3", 3),
        ("true", True),
        ("null", None),
        ("[1, 2]", [1, 2]),
        ('{"a": 1}', {"a": 1}),
        ('"1"', "1"),
        ("abc", "abc"),
        ("007", "007"),
        ("NaN", "NaN"),
        ("Infinity", "Infinity"),
        ("a=b", "a=b"),
        ("", ""),
    ],
)
def test_param_values(text: str, value: Any) -> None:
    assert from_args(["--params", f"x={text}"]).params.x == value


def test_paths_are_text_unless_a_json_list() -> None:
    snakemake = from_args(["--input", "one=1", 'many=["a.txt", "b.txt"]', "odd=[a].txt"])
    assert snakemake.input.one == "1"
    assert snakemake.input.many == ["a.txt", "b.txt"]
    assert snakemake.input.odd == "[a].txt"


def test_wildcards_are_text() -> None:
    assert from_args(["--wildcards", "n=1"]).wildcards.n == "1"


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        (["--input", "calls.vcf.gz"], "NAME=VALUE"),
        (["--input", "=calls.vcf.gz"], "NAME=VALUE"),
        (["--params", "x=1", "x=2"], "more than once"),
        (["--input", "many=[1, 2]"], "JSON list of paths"),
        (["--unknown", "x=1"], "unrecognized arguments"),
        (["--in", "x=1"], "unrecognized arguments"),
    ],
)
def test_usage_errors(argv: list[str], message: str, capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        from_args(argv)
    assert exit_info.value.code == 2
    assert message in capsys.readouterr().err


#: Values that must survive a round trip through ``to_args`` and ``from_args`` unchanged.
SECTIONS: dict[str, dict[str, Any]] = {
    "input": {"vcf": "calls.vcf.gz", "many": ["a b.txt", "c.txt"], "number": "1", "dash": "-x"},
    "output": {"tsv": "out dir/calls.tsv"},
    "params": {
        "ratio": 0.05,
        "count": 3,
        "flag": True,
        "nothing": None,
        "numbers": [1, 2.5],
        "nested": {"a": [1, {"b": None}]},
        "text": "plain text",
        "text_number": "1",
        "text_true": "true",
        "text_list": "[1, 2]",
        "text_quoted": '"quoted"',
        "text_padded": " 1 ",
        "empty": "",
        "equals": "a=b",
        "dash": "--flag",
    },
    "wildcards": {"sample": "P001", "number": "1"},
    "log": {"log": "run.log"},
}


def test_round_trip() -> None:
    snakemake = from_args(to_args(threads=8, **SECTIONS))
    for section, values in SECTIONS.items():
        assert dict(getattr(snakemake, section)) == values
    assert snakemake.threads == 8


def test_to_args_omits_empty_sections() -> None:
    assert to_args() == []
    assert to_args(input={"a": "1.txt"}) == ["--input", "a=1.txt"]


@pytest.mark.parametrize(
    ("sections", "error"),
    [
        ({"input": {"": "a.txt"}}, ValueError),
        ({"input": {"a=b": "a.txt"}}, ValueError),
        ({"input": {"-a": "a.txt"}}, ValueError),
        ({"input": {"a": '["x"]'}}, ValueError),
        ({"input": {"a": 1}}, TypeError),
        ({"input": {"a": ["x", 1]}}, TypeError),
        ({"wildcards": {"a": 1}}, TypeError),
        ({"params": {"a": float("nan")}}, ValueError),
        ({"params": {"a": object()}}, TypeError),
    ],
)
def test_to_args_rejects_values_that_would_not_round_trip(
    sections: dict[str, Any], error: type[Exception]
) -> None:
    with pytest.raises(error):
        to_args(**sections)
