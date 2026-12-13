# snakeshim

Run Snakemake scripts from the command line, without Snakemake.

A script that Snakemake runs through its `script:` directive gets its inputs, outputs and parameters from a `snakemake` object that Snakemake injects.
That makes the script hard to run, test or debug on its own.
With snakeshim, the script imports the object instead, and the same file works both ways:

```python
from snakeshim import snakemake

with open(snakemake.input.table) as f:
    rows = f.read().split()

with open(snakemake.output.txt, "w") as f:
    f.write(f"{len(rows) * snakemake.params.factor}\n")
```

When Snakemake runs the script, `snakemake` is Snakemake's own object, untouched.
When you run it yourself, the object is built from the command line:

```sh
python count.py --input table=table.txt --output txt=count.txt --params factor=2.5
```

There is nothing else to write: no argument parser, no `main()` function.
The import is the only change to an existing script.

## Installation

```sh
pip install snakeshim
```

snakeshim requires Python 3.10 or newer and has no dependencies.
Install it into the environment that runs the script; in a conda environment file, that is the `pip:` section.

## Command line

Each part of the `snakemake` object has its own option, which takes `NAME=VALUE` pairs.

| Option                         | Values                                                |
| ------------------------------ | ----------------------------------------------------- |
| `--input`, `--output`, `--log` | Paths, or JSON lists of paths                         |
| `--params`                     | Parsed as JSON where possible, otherwise kept as text |
| `--wildcards`                  | Always text                                           |
| `--threads`                    | A single integer (default: 1)                         |

```sh
python script.py \
    --input vcf=calls.vcf.gz beds='["a.bed", "b.bed"]' \
    --output tsv=calls.tsv \
    --params min_af=0.05 keep=true genes='["TP53", "KRAS"]' label=tumor \
    --wildcards sample=P001 \
    --log log=calls.log \
    --threads 4
```

This makes `min_af` the number 0.05, `keep` the boolean `True`, `genes` a list and `label` the string `tumor`.
To pass a string that looks like JSON, quote it as a JSON string: `--params 'build="38"'`.
Options can be repeated, but each name may appear only once per option.
Run the script with `--help` to see all options.

## What works outside Snakemake

The stand-in object provides `input`, `output`, `params`, `wildcards`, `log` and `threads`.
Values are read by name, either as an attribute (`snakemake.input.vcf`) or by key (`snakemake.input["vcf"]`).
`get()`, `keys()`, `items()` and truth tests such as `if snakemake.log:` work too.
All of this behaves the same way as on Snakemake's own object.
Asking for a name that was not passed raises an error that lists the available names.

Some things only work under Snakemake.
Access by position (`snakemake.input[0]`), iteration, `in` and `len()` raise a `TypeError` in the stand-in: Snakemake answers them from its list of values, which named arguments cannot reproduce.
The rest of Snakemake's object, such as `config`, `resources`, `rule` and `shell()`, is not available either.
A script that uses any of these still runs under Snakemake, and fails with a clear message when run directly.

## Calling a script from a `shell:` rule

A `shell:` rule runs the script as an ordinary program, with the Python of the rule's own software environment, and the logged command can be copied and rerun by hand.
`to_args` builds the arguments from the rule's values, and the script gets back exactly those values:

```python
import shlex

from snakeshim import to_args


rule count:
    input:
        table="table.txt",
        script="scripts/count.py",
    output:
        txt="count.txt",
    log:
        log="count.log",
    params:
        arguments=lambda wildcards, input, output, threads: shlex.join(
            to_args(
                input={"table": input.table},
                output={"txt": output.txt},
                params={"factor": 2.5},
                threads=threads,
            )
        ),
    threads: 2
    conda:
        "envs/count.yaml"
    shell:
        "python {input.script} {params.arguments} --log log={log.log:q}"
```

Snakemake does not pass `log` to params functions, so the command adds that option itself.
Note that snakeshim has to be installed in two places here: alongside Snakemake for `to_args`, and in the rule's environment for the script.
Params are sent as JSON, so tuples arrive as lists, and `to_args` raises an error for values that JSON cannot represent.

## Related projects

[snakemake-argparse-bridge](https://github.com/cademirch/snakemake-argparse-bridge) solves the opposite problem: it lets a script with an `argparse` command line run under `script:`, by filling in the parsed arguments from the `snakemake` object.
It is the better fit when a script is a command-line tool first.

[snakemk_util](https://github.com/Hoeze/snakemk_util) builds the real `snakemake` object for a rule from its Snakefile, which is handy for developing and debugging a script interactively.
Unlike snakeshim, it needs Snakemake and the workflow to be available.

## Development

The project is managed with [uv](https://docs.astral.sh/uv/):

```sh
uv sync
uv run ruff format .
uv run ruff check .
uv run ty check
uv run pytest
```

One test runs Snakemake itself and is skipped unless Snakemake is installed:

```sh
uv run --group snakemake pytest -m snakemake
```

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org); release-please uses them to write the changelog and cut releases.

## License

MIT, see [LICENSE](LICENSE).
