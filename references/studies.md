# Serial parameter studies

Run from the skill root with Python 3.10+ and the standard library. The [velocity example](../examples/study/velocity.json) calculates Re and Ma at six combinations without starting Fluent.

```sh
python scripts/study.py plan examples/study/velocity.json
python scripts/study.py run examples/study/velocity.json --out ../runs/velocity
python scripts/study.py summary examples/study/velocity.json --out ../runs/velocity
```

`plan` expands the design and checks input paths without creating outputs or starting a worker. Individual physical input checks run inside the chosen tool. `run` needs a new, empty or matching study directory. Running the same command again skips completed and intact attempts. `summary` rebuilds `summary.csv` from an existing study without launching workers. Keep the design, declared files and results available to summarize or resume.

## Design

Use one JSON object with the following keys.

- `tool` names a [calculator](calculators.md) (`dimensionless`, `flow-time`, `inflation`, `pressure`, `reverse-flux`, `sector`, `time-step`, `turbulence`, `y-plus`), an [analyzer](analysis.md) (`convergence`, `grid`), or a trusted driver (`external`).
- `base` contains one complete input object for that tool. Use consistent units and the same extraction method, mesh strategy, reference values, sampling criteria and physics except where explicitly varied.
- Choose `axes` for a Cartesian product of lists or `cases` for specific combinations such as `[{"velocity":5,"length.value":25},{"velocity":10,"length.value":50}]`. Every combination must have the same keys. Dot paths select existing scalar fields. A numeric path segment selects a zero-based list item. Split products above 10,000 combinations.
- `metrics` lists scalar paths in each worker's JSON response, such as `result.Re` for a calculator or `gci_fine_fraction` for the grid analyzer. A required metric missing from a result makes that attempt fail. Omit optional metrics that may be absent, then inspect each outcome.
- `files` lists additional dependencies to fingerprint, including external case/data files, journals, UDFs and imported driver helpers. Paths resolve relative to the study JSON. Analysis CSV inputs are resolved and hashed automatically. For external workers use absolute paths in `base` for files the driver will open, since the working directory is isolated. Declaring files records their hashes without copying them.

## Results and recovery

The root contains a study manifest, an advisory lock and `summary.csv`. Each parameter combination has a stable ID, a current `state.json` and separate `attempt-*` folders with `input.json`, `stdout.txt`, `stderr.txt` and, for readable successful process outputs, `result.json`. Preserve these files. Formula-like strings in CSV receive an apostrophe prefix. Numeric values stay numeric and the JSON retains original text.

The process returns JSON with counts. Exit 0 means a plan or summary succeeded, or all jobs finished. Exit 1 means a run has incomplete jobs. Exit 2 signals a configuration, state, lock or I/O error. `DONE` records completion of a calculation. Inspect the separate `outcome` and metrics before drawing conclusions. For example, `CRITERIA_FAILED` can be a completed analysis. A failed physical criterion must still block acceptance.

- Run again after an ordinary stop. Unstarted cases are `PENDING`. A changed source design, dependency or worker requires a fresh output directory. Never use a new directory to bypass a potentially active external job. Summary checks result hashes, while the next run also verifies the current worker code.
- Investigate `FAILED` using the attempt's output and error. A missing or changed result is also treated as failed. After resolving the issue, use `--retry-failed` to run failed cases again and continue pending cases. Each retry writes a fresh attempt.
- A process killed mid-attempt can leave `RUNNING`. A timeout or explicitly interrupted worker can leave `INTERRUPTED`. Check worker and solver health, license ownership, last checkpoint and completed iterations first. Only after confirming no duplicate operation will start, use `--recover-interrupted`. The flag starts a new attempt for every such job. Actual solver restart from a checkpoint belongs to the driver.
- External studies stop at the first unsuccessful worker and block the entire queue when any job needs recovery or explicit retry. Supply both flags if both conditions apply. Offline tools can continue with other pending cases. `--timeout` is a positive limit in seconds per offline attempt.

## External worker contract

Use a trusted Python driver on the command line with `run STUDY.json --out DIRECTORY --worker DRIVER.py`. The runner uses its own Python interpreter, passes one argument (absolute path to the attempt's `input.json`) and sets the attempt directory as the working directory. The study file cannot specify executable code. The runner executes the driver directly with the user's local privileges. Review and test it first.

A driver that controls Fluent must perform its own preflight, input and session checks, checkpointing, bounded solve, timeout handling, result verification and session cleanup as described in [the adapter guide](pyfluent-mcp.md). It owns all case-specific solver behavior. Never infer a valid restart solely from a run ID.

Write logs to stderr or files. Return exit 0 with a UTF-8 JSON object on stdout, including `"completed":true`, a nonempty `status` describing the actual outcome and any requested scalar metrics. If work is still running or interrupted, return `"status":"RUNNING"` or `"status":"INTERRUPTED"` with `"completed":false` so recovery is required. Errors, absent completion evidence, or nonzero process exit block the queue. The runner treats TIMEOUT or state_uncertain=true as interrupted and STOPPED as a failure. For a deliberate early stop after convergence, the driver must evaluate the evidence and return the verified final outcome. The runner has no built-in Fluent launcher.
