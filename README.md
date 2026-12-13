# snakeshim

Run Snakemake scripts from the command line, without Snakemake.

Scripts that Snakemake runs through `script:` get their inputs, outputs and parameters from a `snakemake` object, and that object only exists while Snakemake is running them.
This is convenient inside a workflow, but it makes a script awkward to work on.
To try out a change or track down a bug, you have to rerun the rule, or temporarily hard-code some paths at the top of the file.

This seems to be a common annoyance with Snakemake scripts, and snakeshim is a small, almost non-invasive way around it.
You import the `snakemake` object instead of relying on Snakemake to inject it, and the script becomes a normal command-line program that still works in your workflow:

```python
from snakeshim import snakemake

with open(snakemake.input.table) as f:
    rows = f.read().split()

with open(snakemake.output.txt, "w") as f:
    f.write(f"{len(rows) * snakemake.params.factor}\n")
```

Inside a workflow nothing changes: `snakemake` is still Snakemake's own object.
When you run the script yourself, snakeshim builds the object from the command line:

```sh
python count.py --input table=table.txt --output txt=count.txt --params factor=2.5
```

That one import is the only change.
There is no argument parser to write and no code to restructure, and you can run, test and debug the script like any other Python program.

## Installation

```sh
pip install snakeshim
```

snakeshim needs Python 3.10 or newer and has no dependencies, so it adds nothing else to your environment.
Install it wherever the script runs; in a conda environment file, list it under `pip:`.

## Command line

Each part of the `snakemake` object has its own option, and each option takes `NAME=VALUE` pairs:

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

Here `min_af` becomes a number, `keep` a boolean and `label` a string.
If you need a string that looks like JSON, quote it as a JSON string: `--params 'build="38"'`.
Running a script with `--help` shows these options.

One thing to keep in mind: values are passed by name, so the script has to read them by name as well, as `snakemake.input.vcf` or `snakemake.input["vcf"]` rather than `snakemake.input[0]`.
Things that only Snakemake knows, such as `snakemake.config`, are not available when you run a script directly, and you get a clear error message if the script asks for them.

If you would rather have a rule run the script as a plain program, see [Calling a script from a `shell:` rule](https://github.com/tedil/snakeshim/blob/main/docs/shell-rule.md).

## Related projects

snakeshim is not the only way to tackle this, and one of these may suit you better.

[snakemake-argparse-bridge](https://github.com/cademirch/snakemake-argparse-bridge) works the other way around: you write a script with a regular `argparse` command line, and it fills in the arguments when the script runs under `script:`.
It is a good choice if your script is a command-line tool first.

[snakemk_util](https://github.com/Hoeze/snakemk_util) builds the real `snakemake` object for a rule from your Snakefile, which is handy for interactive development and debugging.
It needs Snakemake and the workflow at hand.

## Development

Issues and pull requests are welcome.
The project uses [uv](https://docs.astral.sh/uv/):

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
