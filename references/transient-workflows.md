# Transient Workflows

Use this reference for physical transients, sliding mesh, free surfaces, scale-resolving turbulence, startup, and periodic/statistical objectives.

## Time-Step Contract

Use [the time-step calculator](calculators.md#time-step) to estimate the initial step and check all applicable limits.

- Convective, acoustic, interface, rotational, capillary, chemical, diffusion, and structural time scales.
- Cell-based Courant requirements of the selected solver/model.
- Required samples per physical period or blade passage.
- Motion and interface displacement per step.

Record time-step size, temporal scheme, maximum iterations per step, inner convergence criteria, adaptive-step limits, and total simulated physical time.

## Per-Step Acceptance

Residuals per step are diagnostic. Also require the contract's inner monitor and balance criteria. Flag steps that hit maximum inner iterations without meeting the per-step contract.

## Physical-Time Adequacy

For statistical sampling distinguish these periods. Preserve the startup interval when startup itself is the event under study.

1. Initialization/startup interval.
2. Transient burn-in discarded from analysis.
3. Sampling interval used for statistics or cycles.

For periodic cases, compare consecutive cycles by phase-aligned objective histories. For statistically stationary cases, evaluate running means, variance, integral time scale, effective sample count, and confidence interval where practical.

## Time-Step Verification

Repeat the objective extraction using at least one smaller time step while controlling mesh, model, and sampling window. Compare phase, amplitude, mean, RMS, frequency, and integral quantities as applicable. A stable solve at one time step is not time-step verification.

## Output Management

Define autosave frequency from recovery cost and disk limits. Preserve enough fields and sampling frequency to reproduce the requested waveform/statistics without creating uncontrolled output volume.

## Completed flow time

Check Flow Time before and after the run. For accepted steps multiply the fixed step size by the completed count or sum the actual step sizes. The [flow-time helper](calculators.md#flow-time) keeps the restart offset separate. Check whether each inner loop converged early or exhausted its cap. Extra iterations increase computation and may improve the solution of that step. They add no physical time. Files and monitor histories may be sampled less often than the solution advances. Verify the [time integration settings](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_sec_solve_calc_time.html) and [run controls](https://ansyshelp.ansys.com/public/Views/Secured/corp/v251/en/flu_ug/flu_ug_run_calculation_task_page.html) for your release.
