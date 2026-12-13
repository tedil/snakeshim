# snakeshim

Run Snakemake scripts from the command line, without Snakemake.

A script that Snakemake runs through `script:` reads its inputs, outputs and parameters from an injected `snakemake` object, which makes it hard to run, test or debug on its own.
With snakeshim, the script imports that object instead:

```python
from snakeshim import snakemake

with open(snakemake.input.table) as f:
    rows = f.read().split()

with open(snakemake.output.txt, "w") as f:
    f.write(f"{len(rows) * snakemake.params.factor}\n")
```

Under Snakemake, `snakemake` is still Snakemake's own object.
Run directly, it is built from the command line:

```sh
python count.py --input table=table.txt --output txt=count.txt --params factor=2.5
```

The import is the only change to an existing script: no argument parser, no `main()` function.

## Installation

```sh
pip install snakeshim
```

snakeshim needs Python 3.10 or newer and has no dependencies.
Install it into the environment that runs the script (in a conda environment file, under `pip:`).

## Command line

Each part of the `snakemake` object has an option that takes `NAME=VALUE` pairs:

| Option                         | Values                                   |
| ------------------------------ | ---------------------------------------- |
| `--input`, `--output`, `--log` | Paths, or JSON lists of paths            |
| `--params`                     | Parsed as JSON where possible, else text |
| `--wildcards`                  | Text                                     |
| `--threads`                    | An integer (default: 1)                  |

```sh
python script.py \
    --input vcf=calls.vcf.gz beds='["a.bed", "b.bed"]' \
    --output tsv=calls.tsv \
    --params min_af=0.05 keep=true label=tumor \
    --threads 4
```

Here `min_af` is a number, `keep` a boolean and `label` a string.
To pass a string that looks like JSON, quote it as a JSON string: `--params 'build="38"'`.
Run a script with `--help` to see the options.

## What works outside Snakemake

The object built from the command line has `input`, `output`, `params`, `wildcards`, `log` and `threads`.
Values are read by name, as `snakemake.input.vcf` or `snakemake.input["vcf"]`; `get()`, `keys()` and `items()` work too.

Everything else only works under Snakemake: access by position (`snakemake.input[0]`), iteration, `in` and `len()`, as well as `config`, `resources` and the rest of Snakemake's object.
A script that uses these fails with a clear message when run directly.

## Further reading

[Calling a script from a `shell:` rule](https://github.com/tedil/snakeshim/blob/main/docs/shell-rule.md) shows how `to_args` builds the command line when a rule should run the script as an ordinary program.

## Related projects

[snakemake-argparse-bridge](https://github.com/cademirch/snakemake-argparse-bridge) solves the opposite problem: it lets a script with an `argparse` command line run under `script:`.

[snakemk_util](https://github.com/Hoeze/snakemk_util) builds the real `snakemake` object for a rule from its Snakefile, for interactive development and debugging; it needs Snakemake and the workflow.

## Development

```sh
uv sync
uv run ruff format .
uv run ruff check .
uv run ty check
uv run pytest
uv run --group snakemake pytest -m snakemake  # the test that runs Snakemake itself
```

Commit messages follow [Conventional Commits](https://www.conventionalcommits.org); release-please turns them into the changelog and the releases.

## License

[MIT](https://github.com/tedil/snakeshim/blob/main/LICENSE)
