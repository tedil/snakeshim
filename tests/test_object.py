"""The stand-in object, and how ``snakeshim.snakemake`` is resolved."""

from __future__ import annotations

import re
import sys
import types

import pytest

import snakeshim
from snakeshim import Snakemake, from_args


@pytest.fixture
def fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear the cached object, as in a fresh process."""
    monkeypatch.setattr(snakeshim, "_object", None)


def test_named_access() -> None:
    snakemake = from_args(["--input", "vcf=calls.vcf.gz", "bed=genes.bed"])
    assert snakemake.input.vcf == "calls.vcf.gz"
    assert snakemake.input["bed"] == "genes.bed"
    assert snakemake.input.get("vcf") == "calls.vcf.gz"
    assert snakemake.input.get("other") is None
    assert snakemake.input.get("other", "default") == "default"
    assert list(snakemake.input.keys()) == ["vcf", "bed"]
    assert list(snakemake.input.items()) == [("vcf", "calls.vcf.gz"), ("bed", "genes.bed")]
    assert snakemake.input
    assert not snakemake.output
    assert repr(snakemake.input) == "input(vcf='calls.vcf.gz', bed='genes.bed')"


def test_missing_name_lists_the_available_ones() -> None:
    snakemake = from_args(["--input", "vcf=calls.vcf.gz", "bed=genes.bed"])
    message = re.escape("snakemake.input has no 'bam' (available: vcf, bed)")
    with pytest.raises(AttributeError, match=message):
        _ = snakemake.input.bam
    with pytest.raises(KeyError, match=message):
        _ = snakemake.input["bam"]
    message = re.escape("snakemake.output has no 'tsv' (available: none)")
    with pytest.raises(AttributeError, match=message):
        _ = snakemake.output.tsv


def test_list_style_access_raises() -> None:
    """Snakemake answers these from its list of values, so the stand-in must not guess."""
    snakemake = from_args(["--input", "vcf=calls.vcf.gz"])
    with pytest.raises(TypeError):
        len(snakemake.input)  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match="snakemake.input cannot be indexed by position"):
        _ = snakemake.input[0]  # ty: ignore[invalid-argument-type]
    with pytest.raises(TypeError, match="snakemake.input does not support 'in'"):
        _ = "vcf" in snakemake.input
    with pytest.raises(TypeError, match="snakemake.input cannot be iterated"):
        list(snakemake.input)


def test_unknown_attribute_lists_what_is_provided() -> None:
    with pytest.raises(AttributeError, match="snakemake.config is not available outside Snakemake"):
        _ = from_args([]).config


@pytest.mark.usefixtures("fresh")
def test_injected_object_wins(monkeypatch: pytest.MonkeyPatch) -> None:
    injected = Snakemake(input={"vcf": "injected.vcf.gz"})
    monkeypatch.setattr(sys.modules["__main__"], "snakemake", injected, raising=False)
    monkeypatch.setattr(sys, "argv", ["script.py", "--input", "vcf=argument.vcf.gz"])
    assert snakeshim.snakemake is injected


@pytest.mark.usefixtures("fresh")
def test_command_line_without_injected_object(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(sys.modules["__main__"], "snakemake", raising=False)
    monkeypatch.setattr(sys, "argv", ["script.py", "--input", "vcf=argument.vcf.gz"])
    assert snakeshim.snakemake.input.vcf == "argument.vcf.gz"
    # The object is cached, so later changes to argv have no effect
    monkeypatch.setattr(sys, "argv", ["script.py"])
    assert snakeshim.snakemake.input.vcf == "argument.vcf.gz"


@pytest.mark.usefixtures("fresh")
def test_snakemake_package_is_not_taken_for_the_script_object(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """After ``import snakemake``, a script has the package under that name."""
    package = types.ModuleType("snakemake")
    vars(package).update(input=None, output=None)
    monkeypatch.setattr(sys.modules["__main__"], "snakemake", package, raising=False)
    monkeypatch.setattr(sys, "argv", ["script.py", "--threads", "3"])
    assert snakeshim.snakemake.threads == 3


def test_other_module_attributes_do_not_exist() -> None:
    with pytest.raises(AttributeError, match="has no attribute 'other'"):
        _ = snakeshim.other
