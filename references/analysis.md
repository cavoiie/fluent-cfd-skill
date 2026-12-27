# Offline convergence and grid analysis

Run from the skill root with Python 3.10+ and the standard library.

```sh
python scripts/analysis convergence examples/analysis/convergence.json
python scripts/analysis grid examples/analysis/grid.json
```

Use either `rows` (array of records) or `csv` (UTF-8 comma-separated table, headers required). Relative paths resolve from the JSON's folder, or the current folder when reading JSON from stdin with `-`. Match the case, checkpoint and units of the export. The inputs are normalized tables, so convert a native Fluent report file first and retain the original. Each command returns JSON. Read `status` even when exit code is 0. Invalid input returns `INVALID_INPUT` with exit 2. Missing evidence alone produces `NOT_EVALUATED`. A known failure has priority over missing evidence in the convergence CLI. A failed or incomplete evaluation must block acceptance.

## Partial history and evidence

Run `python scripts/analysis convergence examples/analysis/partial-history.json`. The [example](../examples/analysis/partial-history.json) has two usable windows when three are required. It also contains a mass defect and an unexplained warning.

- Read `failed_criteria` and `unevaluated_criteria` independently. Both may contain the same criterion when a known violation and missing values coexist. `missing_evidence` explains the gaps. Each evaluated item reports `status` and `passed` (true, false or null). Treat only literal true as a pass.
- A current violation produces `CRITERIA_FAILED`. Otherwise missing evidence blocks acceptance with `NOT_EVALUATED`. An invalid shared timeline, duplicate name or malformed number is an input error. Without a usable time axis the analyzer cannot start the evaluation.
- `first_observed_failure_index` is the earliest observed violation on the supplied segment for this criterion. For a monitor it is the first failing window's end index. For residuals, balances and monitors the current decision uses the final checks. Early failures that have since recovered remain visible. Boundedness and warning counters cover the whole supplied segment.
- `conservation.*.worst.row` is a zero-based table position. `worst.index` uses the actual sampled index. Monitor `windows` include the available final windows with endpoint indices, absolute range and fitted drift in the monitor unit. `missing_samples` counts extra rows needed for full window geometry. A blank value inside an existing window is flagged separately. Missing values are never filled in. For near-limit monitor and balance comparisons the helper rechecks decimal values represented by the parsed numbers before applying inclusive thresholds.
- Optional `warning_first_indices` maps a warning counter to an observed sample index. Supply it only for a positive event count with verified timing in this segment. A count alone never establishes onset. Keep unsampled event timestamps in the original log.
- For Python callers, `convergence(config, directory)` retains exceptions for missing evidence. To get the CLI-style report use `convergence(config, directory, partial=True)`. Malformed inputs still raise. Input from CSV requires the correct field counts on every row.

## Iterative convergence

The pressure-drop history in [the example](../examples/analysis/convergence.json) is synthetic and illustrates the input format. Its limits do not transfer to other cases. Configure the analysis from the actual case contract and observations.

- Set `mode` to `steady` or `transient_inner`. Supply an iteration counter in `index` with a uniform integer `sample_interval` (default 1). Split restarts and changes of discretization into separate segments. The final `consecutive_checks` records are all tested.
- Copy the contract's `acceptance.residuals.per_equation` to `residuals` and its `consecutive_checks` to the top level. Map every active equation to a column of nonnegative residual magnitudes. The export and limits must use the same scaling and normalization. Logarithms of residuals are unsuitable.
- Copy `acceptance.monitors`. Each monitor needs `name` (column), `unit`, `window` (at least two samples) and limits for both peak-to-peak range and absolute drift. Drift equals the magnitude of the least-squares slope times the window span. Set `maximum_relative_range` and `maximum_relative_drift` as fractions of the magnitude of each window mean or a fixed positive `reference_scale`. Near zero use a physically meaningful fixed scale or `maximum_absolute_range` and `maximum_absolute_drift` in the monitor's unit. All supplied limits must pass. Windows overlap by all but one sample, so W + C − 1 samples are required for C checks of width W.
- Define one `conservation` entry per required balance. Use distinct nonnegative `inlet` and `outlet` column totals after resolving signs and backflow. Each of `source`, `accumulation` and `reference` is a column name or a numeric constant. Supply explicit zeros for absent terms. For mass use the contract's `mass_imbalance_relative_limit` as `limit`. The check is `abs(inlet - outlet + source - accumulation) / reference <= limit`. Positive source adds to the domain and positive accumulation is the rate of increase in inventory. Use a known positive throughput or external scale in the same units. Use an external scale for a closed domain. The worst row index is zero-based.
- Supply nonempty `boundedness` bands per column, with units consistent across the table. Use field extrema over the whole selected segment. Include all required variables and phases. Set `warnings.fatal_errors` and `warnings.unexplained_warnings` from the corresponding transcript. Count unexplained clipping here or as an extra event counter. All counters must be zero. Missing transcript or field data cannot be represented as zero.
- `NUMERICALLY_CONVERGED` covers these declared steady checks. Check that all required physical equations, warnings, runtime and setup criteria are represented before adopting it as a case status. `CRITERIA_FAILED` names failed checks. The utility cannot infer omitted physics from a CSV.

For `transient_inner`, identify a single physical step with a constant integer `step_column`. Provide the inner iteration history and consistent time-discrete accumulation for that step. `INNER_STEP_PASSED` applies only there. Evaluate the other steps separately, then check event coverage, periodicity or statistical stationarity and time-step sensitivity according to [the transient workflow](transient-workflows.md). Preserve the startup interval if that event is the objective.

See [NASA guidance on iterative convergence](https://www.grc.nasa.gov/www/wind/valid/tutorial/iterconv.html) and [Fluent monitoring conventions](https://ansyshelp.ansys.com/public/views/secured/corp/v261/en/flu_ug/flu_ug_sec_solve_monitor.html). Rolling range and drift are explicit analysis choices of this utility.

## Spatial refinement

Optional `max_fine_pair_change` checks the magnitude of the fine–medium change divided by the magnitude of the fine result. Like `max_gci_fraction`, it is a fraction. If either is present, `declared_checks` reports each requested limit, value and verdict. Overall `FAIL` has priority over unknowns. `PASS` covers only the thresholds explicitly supplied. `within_limit` still refers to GCI alone. A two-level `SENSITIVITY_ONLY` result can satisfy an isolated change threshold while providing no observed order. Never treat a threshold-only pass as proof of mesh independence or physical validation. See the [two-limit example](../examples/analysis/grid-limits.json).

Grid thresholds are inclusive. The estimator uses decimal guard digits on the normalized input values, then compares the reported numeric fraction with the limit. For example, results of 1.00 and 1.01 give 0.01 and meet a 1% change limit. Do not compare rounded percentage labels. Preserve adequate precision in source files. No arithmetic can recover digits lost in the export or during input parsing.

[The grid example](../examples/analysis/grid.json) uses the [NASA pressure recovery example](https://www.grc.nasa.gov/www/wind/valid/tutorial/spatconv.html), using the values rounded as published. Expected results are **p ≈ 1.78617**, extrapolate **0.9713003** and fine-grid GCI **0.00103083 as a fraction**, or **0.103083%**. Its optional threshold is illustrative.

Supply two or three rows with an objective column named by `quantity`, its `unit`, and positive `h` in common units. Alternatively use `cells` with `dimensions` of 2 or 3 for a fixed domain and systematic refinement. Effective spacing then scales as `cells^(-1/dimensions)`. Verify `comparable` and `all_converged` using setup, extraction and convergence records for every grid. Both must be true. For anisotropic studies vary one direction at a time and use representative spacings. Do not extrapolate a point value at a moving discontinuity.

With spacings ordered fine to coarse, let `r21 = h2/h1`, `r32 = h3/h2`, `d21 = q2 - q1` and `d32 = q3 - q2`. The monotone single-power model `q(h) = q0 + C h^p` gives

```text
d32/d21 = (r32^p - 1) / (1 - r21^(-p))
q0 = q1 - d21 / (r21^p - 1)
GCI_fine_absolute = 1.25 |d21| / (r21^p - 1)
GCI_fine_fraction = GCI_fine_absolute / |q1|
```

The script uses the direct apparent-order expression for equal refinement ratios and bisection for unequal ratios. See [Celik et al. (2008)](https://doi.org/10.1115/1.2960953) and NASA's discussion of the three-grid safety factor. `GRID_ESTIMATE` reports results for both adjacent pairs. The diagnostic ratio uses `GCI_medium_fraction / (r21^p GCI_fine_fraction)`. A ratio near one alone cannot establish asymptotic convergence because the same three records determine p. Compare p to the discretization and check further refinement when needed. `max_gci_fraction` is optional. Its `within_limit` is separate from the raw fine-pair relative change limit and applies only to the estimated fine-grid uncertainty.

`SENSITIVITY_ONLY` records a reason when there are two grids, any ratio below 1.1, nearly equal values, oscillatory changes, no usable order (numerical range 1e-8 < p ≤ 64), or an unstable relative denominator. For very small objectives use the absolute result if available. `absolute_floor` in the objective's units should represent resolution or iterative noise. A relative numerical floor of 1e-12 times the largest magnitude is always applied. Neither command establishes physical validation.
