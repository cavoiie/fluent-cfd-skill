# Verification, Validation, and Uncertainty

Use this reference before assigning any result status.

## Evidence Ladder

1. **Setup integrity**: geometry scale, zones, properties, boundaries, frames, interfaces, and active models match the contract.
2. **Run integrity**: product version, settings, initialization, monitors, transcript, checkpoints, and outputs are reproducible.
3. **Iterative convergence**: residual, monitor, balance, boundedness, and warning criteria pass together.
4. **Numerical verification**: relevant mesh, time-step, iterative, domain-size, and discretization sensitivities pass.
5. **Physical validation**: independent measurements at matched conditions agree within a declared metric, tolerance and uncertainty. Use analytical solutions and purely numerical benchmarks for verification.
6. **Uncertainty statement**: numerical, input, model-form, and comparison-data uncertainties are identified and quantified where the claim requires it.

Do not collapse these levels into a single word such as "validated."

## Comparison Rules

- Define the comparison quantity, location, averaging method, units, coordinate system, and uncertainty before inspecting agreement.
- Use measurements independent of calibration for validation.
- Compare distributions and integral quantities when both matter.
- Report discrepancies, not only percent agreement. Use stable denominators and absolute errors near zero.
- A sensitivity study without independent truth evidence cannot produce `PHYSICALLY_VALIDATED`.

## Mesh and Time-Step Evidence

Tabulate resolution, cell count/time step, convergence quality, objective value, relative change, and computational cost. Use at least three systematically related levels for observed-order/GCI estimates. See [grid analysis](analysis.md). If only two are affordable, label the result a sensitivity indication rather than asymptotic verification.

## Plausibility Checks

Check limits and signs using simplified calculations: continuity, Bernoulli/pressure-loss estimates, Reynolds/Nusselt correlations, force/momentum balance, heat balance, hydrostatics, rotating-machine relations, or reaction stoichiometry as applicable. Document assumptions.

## Acceptance decision

Record the following evidence.

- Primary status from the case status section below.
- Contract criteria with measured value, threshold, pass/fail, and evidence file.
- Product versions and execution interface.
- Changes from baseline.
- Numerical sensitivity and validation comparisons.
- Remaining uncertainty and blocking risks.
- Exact output paths and session disposition.

If any mandatory criterion lacks evidence, mark it `NOT_EVALUATED`; do not silently treat it as passed.

## Case status

Use PLANNED or PREFLIGHT_FAILED before execution. Report RUNNABLE after setup checks and a bounded smoke test, NUMERICALLY_CONVERGED after the required solution, conservation, warning and time checks, NUMERICALLY_VERIFIED only after relevant sensitivities, and PHYSICALLY_VALIDATED only after the independent experimental comparison. A blocking setup, provenance, numerical or evidence defect is NOT_TRUSTED. Label questions without supporting evidence NOT_EVALUATED.
