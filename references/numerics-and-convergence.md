# Numerics and Convergence

Tie numerical settings to equation stiffness, mesh, active physics, and objective accuracy. Record all non-default controls.

## Discretization and Coupling

- Select SIMPLE, SIMPLEC, PISO, or coupled pressure-velocity treatment from steady/transient behavior, mesh quality, coupling strength, memory, and stability needs.
- Select gradient reconstruction, pressure interpolation, spatial order, temporal order, flux scheme, and limiters explicitly where they affect the case.
- Use first-order staging only as a controlled stabilization phase. Do not accept first-order results as final unless numerical diffusion is shown immaterial to the objective.
- When switching order or coupling, save a checkpoint and verify that monitors approach the same physical state.
- Change under-relaxation, pseudo-time scale, or CFL one controlled variable at a time and record the hypothesis.

## Initialization

Use hybrid, standard, FMG, zone-based, or patched initialization based on the expected field. Verify patched phase fraction, temperature, species, rotation, and pressure fields. Initialization is not a substitute for sufficient domain development time.

## Monitor Contract

Create report definitions before solving for every objective and conserved flow. Capture residual definitions and normalization. Fluent supports report-definition convergence conditions; configure them deliberately rather than relying on iteration count:
https://ansyshelp.ansys.com/public/Views/Secured/corp/v251/en/flu_ug/flu_ug_convergence_conditions.html

For each monitor define:

- Sampling frequency and location/surface.
- Units and sign convention.
- Rolling-window or cycle/statistical test.
- Relative range, normalized slope, uncertainty, or periodicity threshold.
- Required consecutive passing windows.

## Balances

Report signed inlet, outlet, source, accumulation, and net imbalance. Normalize by the declared reference throughput, not by an accidental near-zero net value. Include energy, species, phase, and source balances whenever active.

## Smoke Test

The contract defines a small fixed iteration/time-step count. Pass only if:

- No fatal mesh or solver errors occur.
- Fields remain within declared physical bounds.
- Residuals and monitors do not show sustained explosive growth.
- Balances meet the trial limits. The [controller](controlled-solve.md) applies the contract mass limit after each batch, including the trial.
- Critical settings and monitors remain available.

A smoke-test pass means `RUNNABLE`, not converged.

## Convergence Decision

Begin with [the short-request examples](short-requests.md) when the user only asks if a run is ready. Check the current segment criterion by criterion. Keep known violations visible when a different check lacks evidence. Compare the earliest observed index with the final acceptance interval. Report a specific next observation that could change the diagnosis.

Use [offline analysis](analysis.md) on matching exported histories. Require simultaneous satisfaction of the contract's residual, objective-monitor, balance, warning, boundedness, and runtime criteria. For oscillatory steady attempts, determine whether the flow is physically unsteady before damping it numerically.

## A change of spatial order

Test the affected term. For pressure-driven steady, fully developed plane flow with constant viscosity and no wall motion, axial advection vanishes. With full gap H and G = −dp/ds, the mean speed is GH²/(12μ). Check profile, grid and viscous balance even if two upwind schemes agree. For flows with strong gradients, first-order dissipation can conceal instability. Read back [the selected scheme](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_th/flu_th_SolveDiscretization_spatial.html) and compare physical targets from matching restarts.
