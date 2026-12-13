# Calling a script from a `shell:` rule

Sometimes a rule should run a script as an ordinary program instead of through `script:`.
The script then runs with the Python of the rule's own software environment, and the logged command can be copied and rerun by hand.

`to_args` builds the command line for this from the rule's values, and the script gets back exactly those values:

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

The script itself is the same as under `script:`; it only needs the `from snakeshim import snakemake` line.

## Things to know

- `to_args` returns a list of arguments, and `shlex.join` turns it into one safely quoted string.
- Snakemake does not pass `log` to params functions, so the command adds that option itself.
- snakeshim has to be installed in two places: alongside Snakemake for `to_args`, and in the rule's environment for the script.
- Params are sent as JSON, so tuples arrive as lists, and `to_args` raises an error for values that JSON cannot represent.
- Listing the script as an input makes Snakemake rerun the rule when the script changes.
