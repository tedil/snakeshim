"""Run Snakemake scripts from the command line, without Snakemake.

A script imports the ``snakemake`` object instead of relying on Snakemake to inject it::

    from snakeshim import snakemake

When Snakemake runs the script (``script:`` or ``wrapper:``), this is Snakemake's own object.
When the script is run directly, the object is built from the command line::

    python script.py --input vcf=calls.vcf.gz --output tsv=calls.tsv --params min_af=0.05
"""

from __future__ import annotations

import argparse
import json
import sys
import types
from collections.abc import ItemsView, KeysView, Mapping, Sequence
from typing import Any, NoReturn

from .version import __version__

__all__ = ["Named", "Snakemake", "__version__", "from_args", "to_args"]

#: Sections that take ``NAME=VALUE`` pairs, in the order ``to_args`` emits them.
SECTIONS = ("input", "output", "params", "wildcards", "log")


class Named:
    """The named values of one section, such as ``snakemake.input``.

    Values are read as attributes (``input.vcf``) or by key (``input["vcf"]``).
    ``get()``, ``keys()``, ``items()`` and truth tests work as well.
    All of these behave the same way on Snakemake's own object.

    Access by position, iteration, ``in`` and ``len()`` raise ``TypeError``.
    Snakemake answers those from its list of values, which named arguments cannot reproduce.
    """

    def __init__(self, section: str, values: Mapping[str, Any]) -> None:
        self._section = section
        self._values = dict(values)

    def __getattr__(self, name: str) -> Any:
        # Private and dunder lookups (from copy or pickle, say) are never value names
        if name.startswith("_"):
            raise AttributeError(name)
        try:
            return self._values[name]
        except KeyError:
            raise AttributeError(self._missing(name)) from None

    def __getitem__(self, name: str) -> Any:
        if not isinstance(name, str):
            raise TypeError(f"snakemake.{self._section} cannot be indexed by position; use a name")
        try:
            return self._values[name]
        except KeyError:
            raise KeyError(self._missing(name)) from None

    def __iter__(self) -> NoReturn:
        raise TypeError(f"snakemake.{self._section} cannot be iterated; use keys() or items()")

    def __contains__(self, name: object) -> NoReturn:
        # Without this, `in` falls back to __iter__ and Python swaps in a generic message
        raise TypeError(f"snakemake.{self._section} does not support 'in'; use keys()")

    def __bool__(self) -> bool:
        return bool(self._values)

    def __repr__(self) -> str:
        values = ", ".join(f"{name}={value!r}" for name, value in self._values.items())
        return f"{self._section}({values})"

    def get(self, name: str, default: Any = None) -> Any:
        """Return the value for ``name``, or ``default`` if it is missing."""
        return self._values.get(name, default)

    def keys(self) -> KeysView[str]:
        """Return the names."""
        return self._values.keys()

    def items(self) -> ItemsView[str, Any]:
        """Return ``(name, value)`` pairs."""
        return self._values.items()

    def _missing(self, name: str) -> str:
        available = ", ".join(self._values) or "none"
        return f"snakemake.{self._section} has no {name!r} (available: {available})"


class Snakemake:
    """Stand-in for Snakemake's script object, used when a script runs outside Snakemake.

    It has ``input``, ``output``, ``params``, ``wildcards`` and ``log`` (each a :class:`Named`),
    plus ``threads``.
    """

    def __init__(
        self,
        *,
        input: Mapping[str, Any] | None = None,
        output: Mapping[str, Any] | None = None,
        params: Mapping[str, Any] | None = None,
        wildcards: Mapping[str, Any] | None = None,
        log: Mapping[str, Any] | None = None,
        threads: int = 1,
    ) -> None:
        self.input = Named("input", input or {})
        self.output = Named("output", output or {})
        self.params = Named("params", params or {})
        self.wildcards = Named("wildcards", wildcards or {})
        self.log = Named("log", log or {})
        self.threads = threads

    def __getattr__(self, name: str) -> NoReturn:
        raise AttributeError(
            f"snakemake.{name} is not available outside Snakemake; "
            "snakeshim provides input, output, params, wildcards, log and threads"
        )

    def __repr__(self) -> str:
        sections = ", ".join(repr(getattr(self, section)) for section in SECTIONS)
        return f"Snakemake({sections}, threads={self.threads})"


def from_args(argv: Sequence[str] | None = None) -> Snakemake:
    """Build the ``snakemake`` object from command-line arguments (default: ``sys.argv``).

    ``--input``, ``--output``, ``--params``, ``--wildcards`` and ``--log`` take ``NAME=VALUE``
    pairs.
    Params are parsed as JSON where possible and kept as text otherwise.
    Inputs, outputs and logs are paths or JSON lists of paths.
    Wildcards are always text.

    Invalid arguments exit with a usage message, as in any ``argparse`` program.
    """
    parser = _parser()
    args = parser.parse_args(argv)
    sections = {}
    for section in SECTIONS:
        try:
            sections[section] = _pairs(section, getattr(args, section))
        except ValueError as e:
            parser.error(str(e))
    return Snakemake(threads=args.threads, **sections)


def to_args(
    *,
    input: Mapping[str, Any] | None = None,
    output: Mapping[str, Any] | None = None,
    params: Mapping[str, Any] | None = None,
    wildcards: Mapping[str, str] | None = None,
    log: Mapping[str, Any] | None = None,
    threads: int | None = None,
) -> list[str]:
    """Encode values as command-line arguments that :func:`from_args` parses back unchanged.

    Use this to call a script from a ``shell:`` rule.
    ``shlex.join`` turns the result into a single, safely quoted string.
    Params are encoded as JSON, so tuples come back as lists.
    """
    args: list[str] = []
    for section, values in zip(SECTIONS, (input, output, params, wildcards, log), strict=True):
        if not values:
            continue
        args.append(f"--{section}")
        for name, value in values.items():
            if not name or "=" in name or name.startswith("-"):
                raise ValueError(
                    f"invalid {section} name {name!r}: names must not be empty, "
                    "contain '=' or start with '-'"
                )
            args.append(f"{name}={_text(section, name, value)}")
    if threads is not None:
        args += ["--threads", str(threads)]
    return args


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        # Require full option names, so that --in is not accepted for --input
        allow_abbrev=False,
        description=(
            "This script was written for Snakemake and reads its inputs, outputs and parameters "
            "from the snakemake object. To run it directly, pass them with the options below."
        ),
        epilog=(
            "Values for --params are parsed as JSON where possible (0.05, true, [1, 2]) and kept "
            "as text otherwise. To pass text that looks like JSON, quote it as a JSON string, "
            "for example 'build=\"38\"'. "
            "Values for --input, --output and --log are paths or JSON lists of paths."
        ),
    )
    helps = {
        "input": "input files",
        "output": "output files",
        "params": "parameters",
        "wildcards": "wildcard values",
        "log": "log files",
    }
    for section in SECTIONS:
        parser.add_argument(
            f"--{section}",
            nargs="*",
            action="extend",
            default=[],
            metavar="NAME=VALUE",
            help=helps[section],
        )
    parser.add_argument("--threads", type=int, default=1, help="number of threads (default: 1)")
    return parser


def _pairs(section: str, items: Sequence[str]) -> dict[str, Any]:
    """Parse ``NAME=VALUE`` items into a dict.

    Raises ``ValueError`` for an item that is not a pair and for a repeated name.
    """
    values: dict[str, Any] = {}
    for item in items:
        name, separator, text = item.partition("=")
        if not separator or not name:
            raise ValueError(f"--{section} expects NAME=VALUE pairs, got {item!r}")
        if name in values:
            raise ValueError(f"--{section} got {name!r} more than once")
        values[name] = _value(section, name, text)
    return values


def _value(section: str, name: str, text: str) -> Any:
    """Convert the text of one pair into its value."""
    if section == "wildcards":
        return text
    if section == "params":
        try:
            return _decode(text)
        except ValueError:
            return text
    # A path, or a JSON list of paths
    if not text.startswith("["):
        return text
    try:
        value = _decode(text)
    except ValueError:
        return text
    if not all(isinstance(item, str) for item in value):
        raise ValueError(f"--{section} {name}: expected a path or a JSON list of paths, got {text}")
    return value


def _text(section: str, name: str, value: Any) -> str:
    """Encode ``value`` as text that :func:`_value` converts back into the same value."""
    if section == "params":
        if isinstance(value, str) and not _is_json(value):
            return value
        return json.dumps(value, allow_nan=False)
    if section == "wildcards":
        if not isinstance(value, str):
            raise TypeError(f"wildcard {name!r} must be a string, got {type(value).__name__}")
        return value
    if isinstance(value, str):
        if value.startswith("[") and _is_json(value):
            raise ValueError(f"{section} {name!r}: the path {value!r} would be read as a JSON list")
        return value
    if isinstance(value, (list, tuple)) and all(isinstance(item, str) for item in value):
        return json.dumps(list(value))
    raise TypeError(
        f"{section} {name!r} must be a path or a list of paths, got {type(value).__name__}"
    )


def _decode(text: str) -> Any:
    """Parse ``text`` as strict JSON; raise ``ValueError`` if it is not valid JSON."""
    return json.loads(text, parse_constant=_no_constant)


def _no_constant(name: str) -> NoReturn:
    # Python's json module accepts NaN and Infinity, which are not valid JSON
    raise ValueError(f"{name} is not valid JSON")


def _is_json(text: str) -> bool:
    try:
        _decode(text)
    except ValueError:
        return False
    return True


#: Cache for ``snakeshim.snakemake``, filled on first access.
_object: Any = None


def __getattr__(name: str) -> Any:
    """Provide ``snakeshim.snakemake`` lazily.

    This is the object that Snakemake injected into the running script if there is one.
    Otherwise it is built from the command line, which is parsed only once.
    """
    global _object
    if name != "snakemake":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _object is None:
        injected = getattr(sys.modules.get("__main__"), "snakemake", None)
        _object = injected if _is_script_object(injected) else from_args()
    return _object


def _is_script_object(candidate: Any) -> bool:
    """Return whether ``candidate`` looks like Snakemake's script object.

    A script that ran ``import snakemake`` has the package under that name instead.
    """
    return (
        candidate is not None
        and not isinstance(candidate, types.ModuleType)
        and hasattr(candidate, "input")
        and hasattr(candidate, "output")
    )
