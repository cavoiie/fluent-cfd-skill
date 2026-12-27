# Controlled solves with a prepared session

Use this Python helper only after the user requests execution and you have identified the session, reviewed its setup, checked the mesh, protected the previous state, initialized or restored the intended solution and connected monitoring. The caller owns the solver and retains responsibility for its lifetime. The helper neither launches nor exits Fluent, loads no case, never initializes, and never changes models or numerical settings.

With the skill directory on the Python import path, pass a validated case contract, the solver and a **read-only** observation function. In this fragment `solver` and `observe` come from the existing integration.

```python
from pathlib import Path
import json
from scripts.controlled_solve import run_controlled
from scripts.validate_case_contract import load_contract

path = Path("duct.json").resolve()
contract = load_contract(path)
result = run_controlled(solver, contract, observe, base=path.parent)
print(json.dumps(result, allow_nan=False, indent=2))
```

## Observation adapter

Implement `observe(solver)` from actual transcript, solver counters, report definitions and monitor histories. Keep only JSON-native values, convert NumPy scalars to Python values, and never substitute a constant successful flag for a missing check. The adapter validates the evidence against the project setup and must align samples and counters. The helper checks the returned evidence before continuing. See [the fake-solver tests](../tests/test_controlled_solve.py) for a protocol example with synthetic values for tests only.

| When | Required evidence |
|---|---|
| Every call | `case_id` matching the confirmed case and `position`, a nonnegative absolute integer counter of steady iterations or physical time steps. Transient runs also need a finite `flow_time_seconds`. |
| Before the baseline | `preflight_ok` true after actual session, identity, version, mesh, monitor, checkpoint and setup checks. Set `stop_requested` true to veto execution. |
| After each command | `source` identifying the new batch evidence, a nonnegative `residuals` mapping for all contract equations, a finite `monitors` mapping for all contract objectives, and `mass_imbalance_relative` using the contract reference. |
| After each command | `stable`, `bounded` and `settings_verified` must all be true. Check the entire batch for explosive trends, physical bounds, active-equation balances and settings drift. Supply exact integer counts `fatal_solver_errors`, `unexplained_clipping_events` and `unexplained_warnings`. Any nonzero count stops execution. |
| Transient batches | `all_inner_steps_passed` must be true after checking **every** physical step. Confirm the actual physical time increment. Include source and storage terms in the mass balance. |

The helper applies the contract's mass imbalance limit to every batch, including the smoke test. If startup cannot yet meet that limit, inspect the run before proceeding. The observer can request an early stop after a passing batch with `stop_requested=True`. Use that to stop when independently evaluated [convergence criteria](analysis.md) pass. The helper never assigns a convergence or validation label.

## Budget, checkpoints and failure

- Requires a local case input for contract validation and shared writable storage visible at the same path to Fluent and Python. Before the first advance and after each accepted batch, the controller checks the new `.cas.h5` and `.dat.h5` paths for two distinct, non-symlink files with HDF5 signatures. A header check cannot prove completeness or restartability. Verify the saved pair independently before relying on it for recovery. This is an additional checkpoint for an already prepared solver. Protect any pre-existing solution **before** loading or preparing this session.
- The budget counts additional iterations or steps in this invocation, including the smoke test. The checkpoint interval caps batch size. Transient mode limits additional simulated duration by whole fixed steps using `maximum_physical_time_seconds`. When continuing an earlier run, subtract the time and steps already consumed from shared project budgets first.
- `maximum_wall_time_minutes` controls dispatch using a monotonic clock. A synchronous in-flight RPC can outlast the deadline. Use transport or scheduler limits if hard interruption is required. The helper never interrupts or kills a session. Timeouts do not trigger a retry.
- `PREFLIGHT_FAILED`, `STOPPED`, `TIMEOUT` and `BUDGET_REACHED` are control outcomes. Inspect `events`, `checkpoints`, `failed_stage`, `confirmed_steps` and `state_uncertain` before further action. A stale counter, shortened batch, solver exception, failed save or insufficient evidence stops dispatch. A solver's early convergence stop can shorten a batch. Inspect the actual counter and histories before classifying it.
- On supported sessions with [PyFluent resilient mode](https://fluent.docs.pyansys.com/version/stable/user_guide/resilient_mode.html) already enabled, a new failure outcome may supply `rolled_back`. A null means unknown. Confirm the actual restored state before resuming. No feature activation, automatic reload or retry occurs here.

API scope is based on the locally inspected PyFluent 0.37.2 generated settings for Fluent 2024 R1. The helper calls `settings.solution.run_calculation.iterate(iter_count=...)` or `dual_time_iterate(time_step_count=..., max_iter_per_step=...)`, and `settings.file.write_case_data(file_name=...)`. It checks the solver's time mode, fixed time step and idle state. It supports steady and conventional fixed-step implicit transient runs only. Verify the API, units, live labels and file conventions for other versions before use. Tests use a fake solver and do not certify live execution.
