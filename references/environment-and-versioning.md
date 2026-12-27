# Environment and Versioning

Read this reference before any live Fluent operation.

## Preflight Record

Capture:

- Operating system and execution host.
- Fluent product version and executable path.
- PyFluent package and Python versions, if used.
- Automation interface and its callable schema.
- Solver mode, 2D/3D, precision, processor count, graphics mode, and working directory.
- License server variables and whether a session already exists. Do not print license secrets.
- Input path existence, extension, size, timestamp, and hash where possible.
- Output directory writability and free space.

Run `python scripts/audit_environment.py --json` in a trusted local environment. It checks the current Python, active venv and Conda paths and Fluent-named environments under ~/.venvs, ~/.virtualenvs and ~/.conda/envs. Add other trusted executables with repeated `--python PATH` options. Each candidate runs an isolated Python subprocess that imports packages. Review the candidate paths first on shared hosts. The probe cannot identify every system installation, active session or user-site-only package.

Inspect each interpreter's import errors, package versions and declared Fluent versions. `offline_readers` identifies independent h5py and NumPy environments. `ansys_roots` checks AWP_ROOTnnn paths and known executable locations. A candidate is a preliminary match. The audit does not start a process for Fluent, check out a license or test an MCP connection. For MCP inspect [adapters](pyfluent-mcp.md). For an optional new-session rollback capability inspect [session tools](session-tools.md).

## Compatibility Rule

Do not infer compatibility from import success alone. Compare the detected Fluent and PyFluent versions against the official documentation for that release. Record the documentation URL and access date in the execution report.

As a known legacy boundary, current PyFluent documentation states that Fluent releases before 2024 R2 were supported by PyFluent 0.37 and earlier and are not supported by current PyFluent releases. Recheck this statement when acting because compatibility changes over time:

- https://fluent.docs.pyansys.com/version/stable/getting_started/installation.html
- https://fluent.docs.pyansys.com/version/stable/changelog.html

If compatibility is uncertain, use `PLAN-ONLY` or a version-matched journal/batch workflow. Do not upgrade packages or change the Ansys installation without explicit user authorization.

## Launch Policy

Before launch:

1. Inspect for a reusable active session.
2. State that a new process may consume a Fluent license.
3. Select product version explicitly when multiple roots exist.
4. Select the explicit dimension and precision from the case contract.
5. Set processor count from the contract and local resource limit.
6. Use a dedicated working/output directory.
7. Start transcript capture immediately.

Track whether the task created the session. Close task-created sessions after securing the outputs unless the user requests otherwise. Preserve pre-existing sessions unless the user asks to close them.

## Path and File Policy

- Resolve and verify every path before passing it to Fluent.
- Prefer absolute paths and Fluent-compatible separators.
- Use ASCII staging paths when a specific Fluent/version interface fails on Unicode paths; preserve a mapping to the original path.
- Never overwrite the sole original case, data, mesh, journal, or UDF source.
- Write outputs atomically where possible and include case identifier, stage, and timestamp in names.

## Official Sources

Use official Ansys Help and PyFluent documentation for product behavior:

- https://ansyshelp.ansys.com/
- https://fluent.docs.pyansys.com/version/stable/

Do not use forum advice as the sole authority for solver settings or compatibility.
