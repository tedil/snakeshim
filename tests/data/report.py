"""A test script written the way users write theirs: plain statements that read ``snakemake``.

It uses every kind of access the stand-in supports, so the tests can check that Snakemake's
object and the stand-in give the same result.
"""

import json

from snakeshim import snakemake

rows = []
for path in [snakemake.input.table, *snakemake.input["parts"]]:
    with open(path) as f:
        rows += f.read().split()

result = {
    "rows": rows,
    "params": dict(snakemake.params.items()),
    "label": snakemake.params["label"],
    "missing": snakemake.params.get("missing", "default"),
    "outputs": sorted(snakemake.output.keys()),
    "threads": snakemake.threads,
}

with open(snakemake.output.json, "w") as f:
    json.dump(result, f)

with open(snakemake.log.log, "w") as f:
    f.write(f"{len(rows)} rows\n")
