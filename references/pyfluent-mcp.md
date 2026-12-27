# PyFluent and MCP adapters

## Discover the actual interface

Prefer version-matched [PyFluent Settings API](https://fluent.docs.pyansys.com/version/stable/api/api_contents.html) commands. A trusted wrapper with typed operations can also be used. Obtain the host's actual tool descriptions, schemas, server identity and permissions. An exported MCP `tools/list` response can be checked offline.

```sh
python scripts/mcp_catalog.py examples/mcp/catalog.json
python scripts/mcp_catalog.py catalog.json --prefix mcp__fluent__
```

Supply all pages as one list or a complete response. Use an exact namespace for a combined catalog. The sample contains synthetic schemas, including one deliberately missing schema. The script maps recognized names to possible roles and lists parameters, duplicates and unusable schemas. It does not contact a server, validate every JSON Schema constraint or grant permission. Examine actual descriptions, defaults, modes, effects, parameter units and returns before calling anything.

- The [Ansys server v0.11.0](https://github.com/ansys/pyfluent-mcp/tree/v0.11.0) includes `connect`, `disconnect`, `session_status`, `solver_status`, settings discovery and inspection, `validate_code` and `run_code`. A connection may launch a process. Verify ownership and close behavior. Disconnecting a client and exiting a solver are distinct operations.
- Other local wrappers may expose `launch_fluent`, `connect_to_fluent`, `read_case`, `iterate`, `write_case_data` or `exit_fluent`. Require matching live schemas. Code execution and TUI access do not imply any typed operation is available.
- Confirm installed product compatibility separately via [environment checks](environment-and-versioning.md). The [v0.11.0 package metadata](https://github.com/ansys/pyfluent-mcp/blob/v0.11.0/pyproject.toml) specifies Python 3.12+ and ansys-fluent-core 0.43.0+. Keep legacy Fluent 2024 R1 on a separately supported client. Do not upgrade a working environment implicitly.
- If an operation is unavailable, continue read-only analysis or prepare a version-matched script with explicit untested status.

## Safe sequence

1. Identify host, session owner and active processes. Launch only within task scope with explicit version, dimension, precision, processor count and working directory. Preserve attached sessions and disable ownership-based cleanup for them. Check defaults even when attaching.
2. Capture the transcript and confirm idle state. Read existing case identity, data presence, settings, zones and warnings. For review of the current case, avoid loading a file.
3. Before replacing an attached session's contents, verify replacement authority and save the resident case and any solution in a new directory. Check the files before reading new inputs. Use [session protection](session-tools.md). Missing evidence, a busy solver or an unverified checkpoint blocks replacement.
4. Read and verify the intended case and any matching data, inspect mesh and setup, then protect the working baseline before making changes. Do not initialize over a restart. Apply a coherent set of changes through typed settings, record readback, set monitors and confirm a prepared solution.
5. Follow [controlled solves](controlled-solve.md) for smoke tests, evidence and checkpoints. Save requested outputs in the project. Respect the user's instructions regarding sessions. Never close a pre-existing session without explicit permission.

## Fallbacks and failures

For an explicit TUI fallback verify the command path and prompts against the actual product version, capture each response and verify state. Stop at an unexpected prompt. Use reviewed, scoped code only with the required authority. Check filesystem access, external inputs and [UDF safety](udf-and-security.md). Static code checks cannot predict solver effects.

After a timeout, query session health, process status, counters and artifacts before retrying. Automatic retries are appropriate only for idempotent reads. Never duplicate an in-flight launch, advance, save or close. Keep manual checkpoints even with resilient mode.

## Reading an existing monitor

Reuse the solver session. Record the installed package and server versions. Inspect `solver.monitors` and on older releases `solver.monitors_manager`. Check the available methods and signatures before making a call. For a compatible manager, list `get_monitor_set_names()`, choose an existing name and call `get_monitor_set_data(name)`. A missing manager, missing monitor set, empty samples and an RPC failure require different checks. Confirm report definition, force surfaces, directions, references, sampling frequency and whether iterations have actually advanced.

An event handler such as `refresh(session, event_info)` expects event context. Avoid calling it without arguments. Never initialize or iterate simply to read monitor history. See [current examples](https://fluent.docs.pyansys.com/version/stable/user_guide/monitors.html), [older session example](https://github.com/ansys/pyfluent/discussions/2958) and [monitor methods in PyFluent v0.37.2](https://github.com/ansys/pyfluent/blob/v0.37.2/src/ansys/fluent/core/streaming_services/monitor_streaming.py#L109-L161).

## Reports and acceptance

Some printing commands yield no Python data. In a [maintainer example](https://github.com/ansys/pyfluent/issues/3383) a named flux definition is computed with `solver.solution.report_definitions.compute(report_defs=[name])`. Check the available settings namespace, signature and data state first. Inspect the raw return shape before indexing. If a version returns None, use a fresh report file with explicit units and time indices. Validate signs against an independently read sample for the identical surface set.

Capture job-specific logs from before the solve. Neither a successful RPC nor an error callback alone covers numerical failure. During authorized bounded trials, verify progress relative to checkpoints, monitor values, warnings and finite fields. Allow asynchronous evidence to reach the same batch boundary. Isolate failed or incomplete outputs. Check the [error event path](https://github.com/ansys/pyfluent/blob/v0.35.0/src/ansys/fluent/core/streaming_services/events_streaming.py#L399-L416) for the installed version.
