# Diagnostics and Controlled Recovery

Preserve the failing state and evidence before changing controls. Diagnose in this order: execution environment, file/state integrity, mesh, units/properties, boundaries, initialization, model formulation, numerics, then resource limits.

## Read-only triage

| Observation | First comparison | Safe next step |
|---|---|---|
| Transcript stopped updating | Same job and checkpoint, two counter readings, monitor times, active log path and write interval | When counters move, investigate reporting first. Otherwise inspect the driver, pending input and scheduler state. A live PID alone proves little. |
| Timeout after advancing | Before/after counters, requested increment, task identity, remaining budget and any active operation | Reconcile completed work. Do not redispatch while status is uncertain. Preserve the latest known good artifacts. |
| Setter or UDF reports success but the value is unchanged | Current session, zone ID/type, enabled physical model, effective field or assignment and readback after the last structural change | Verify the loaded library or active setting. Test a single authorized change on a protected copy, then read it back. |
| Job stopped with a success code | Requested count, actual counters, authorized early stop and an actual numeric monitor result | Report completion and acceptance independently. A missing number stays missing. |
| Incomplete history and unrelated failure | Same scheme segment, per-check threshold and raw first event | Record both blockers. Complete the missing evidence without treating it as a fix for the known failure. |

For an explanation request, stop at a diagnosis and the next distinguishing observation. If an authorized trial repeats the same failure without new evidence, stop and reconsider the hypothesis before spending another batch. Record one hypothesis, one change, the budget used and the outcome.

## Evidence Capture

Record the last successful checkpoint, exact error/warning text, iteration/time step, residual and monitor histories, balance report, field extrema, mesh-quality extrema, changed settings, process health, memory/disk state, and transcript tail.

## Launch, License, and Connection

- Distinguish missing executable, incompatible client, license denial, startup timeout, firewall/gRPC failure, and stale session.
- After timeout, inspect the existing process/session before retrying.
- Do not repeatedly launch new sessions or terminate a pre-existing session automatically.

## Divergence or Floating-Point Exception

1. Stop the long run and save evidence if the session remains responsive.
2. Check negative volume/connectivity and locate worst cells.
3. Verify scale, units, absolute/gauge pressure, density, viscosity, heat sources, phase fractions, and boundary magnitudes.
4. Inspect field extrema and the first equation/region that becomes unbounded.
5. Verify initialization and interfaces.
6. Test one hypothesis with one controlled change and a bounded smoke run.

Possible numerical treatments such as smaller time step, lower CFL, staged spatial order, reduced relaxation, pseudo-transient controls, or bounded schemes must follow physical/setup checks and must be recorded as hypotheses, not cures.

## Reversed Flow

Quantify affected outlet area and duration. Determine whether recirculation is physical, outlet placement is inadequate, or initialization is transient. Verify all backflow properties. Do not suppress the warning without showing that objective quantities and balances are unaffected.

## Residual Stall or Oscillation

Inspect objective drift, balances, equation scaling, local residuals, mesh regions, and physical unsteadiness. A stable objective with a residual plateau may be acceptable only if the contract permits it and conservation passes. A periodic physical solution should move to a transient workflow rather than be over-damped.

## Recovery Log

For every attempt record hypothesis, single change, checkpoint, bounded run length, evidence, outcome, and whether the change was retained or reverted. Never attribute recovery after stacking untested changes.

## Repeated stall near the same output size

If a standalone run advances but a driven one stalls at similar byte counts for different cases, check blocked output pipes early. A repeatable threshold is a clue. Pipe capacity and logging paths vary. Compare job ID, counters and callback updates twice. Inspect PyFluent and solver versions, Slurm launch options and redirection, and any parent capturing stdout and stderr. Check the [prior PyFluent Slurm change](https://github.com/ansys/pyfluent/pull/2341) against the installed version and actual launch mode.

Preserve the last trustworthy restart and keep Python-dependent boundary conditions alive. For an authorized short comparison on a copy, continuously drain both streams concurrently or redirect them to separate files. Check progress past the old threshold, callback values and solver counters. Toggling console transcript alone may leave a pipe blocked. Reconcile the original job before any restart or resubmission.
