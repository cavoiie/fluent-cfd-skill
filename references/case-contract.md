# Case contract

Copy a [steady template](../assets/case-contract.template.json) or [transient template](../assets/transient-contract.template.json) to the project. Both are illustrative drafts. Start with `--draft` to check structure, then use the normal check after completing the project fields.

```sh
python scripts/validate_case_contract.py assets/case-contract.template.json --draft --json
python scripts/validate_case_contract.py assets/transient-contract.template.json --draft --json
python scripts/validate_case_contract.py path/to/project/duct.json --json
```

Exit 0 indicates a pass in the named scope. Exit 1 identifies invalid fields. Exit 2 signals an unreadable or malformed input. Treat warnings explicitly. A valid file alone proves neither the physics nor live solver readiness. Use `load_contract(path)` for strict parsing in Python and `validate(contract, base=path.parent)` for local paths.

## Complete the draft

- Replace the example ID, objective, paths, dimension, precision and processor cap. Local paths resolve from the contract's directory. Provide a nonempty file and a distinct output directory. Confirm permissions, space, case/data identity and file contents separately.
- Choose an actual model and justify it. Set the regimes to include exactly the chosen time mode. Record properties, material state and assumptions. Match expected zone names and types. Declare a finite value with unit or a named profile with unit per input. Check every profile and sign against the case.
- Set mesh and wall goals, refinement levels and the acceptable relative change of the engineering quantity. Use at least three systematically related levels for observed order and GCI. Confirm the basis for provisional limits before final acceptance.
- Fill in `acceptance.residuals.per_equation` for all active equations with positive thresholds using the stated normalization. Give each monitor a name, unit and window of at least two samples. Supply limits for **both** range and drift, absolute or relative, as documented in [analysis](analysis.md). Near zero use an absolute error or a fixed positive `reference_scale`. State how the mass denominator is formed and account for any sources and storage. Define all additional active balances and field bounds in the analysis and observation adapter.
- Define the required outputs. Remove `template` or set it to false only after reviewing the values. The validator checks declared structure, types, ranges and paths. Confirm completeness against live equations, mesh and field histories separately.

## Run limits

For steady runs, specify smoke iterations, checkpoint interval, total iterations and elapsed minutes. In transient mode provide smoke steps, checkpoint interval in steps, fixed physical time step in seconds, maximum iterations per step, maximum steps, additional physical duration in seconds and elapsed minutes. The limits include the smoke run. See [the controller](controlled-solve.md) for blocking calls and explicit monitoring. The transient monitor windows describe inner iterations. Define event or sampling criteria separately in the [transient workflow](transient-workflows.md).

## Interpreting evidence

Use residuals, objective stability, balances, boundedness and warnings together. Record each change with time, interface, old and new values, reason and readback. Identify sensitivity comparisons and uncertainty. For physical validation give `independent_reference`, `reference_kind` (`experiment` or `observation`), `comparison_metric` including units and `tolerance`. Leave the reference null when unavailable. Compare conditions, uncertainty and actual discrepancies before assigning a status.
