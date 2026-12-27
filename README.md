# Fluent CFD Skill

English · [简体中文](README.zh-CN.md) · [Example prompts](PROMPTS.md) · [MIT license](LICENSE)

Use Codex to estimate Fluent inputs, inspect saved files, diagnose residual and balance histories, and plan or control a run. The bundled Python tools also work from the command line.

For brief questions such as “Is this ready?”, attach the available inputs, logs or files. The [worked checks](references/short-requests.md) cover geometry, wall coverage, time resolution, convergence and mesh verification. An incomplete pressure history can still reveal a mass defect.

## Try an offline check

> Use $fluent-cfd to estimate the first prism height for fully developed flow through a smooth pipe. Use a 25 mm diameter, 2 m/s mean speed, 1000 kg/m³ density, 1 cP dynamic viscosity and target y+ = 1. State the assumptions.

The example gives 9.72 μm from the wall to the first cell center, or about 19.44 μm for a centered, wall-normal prism. [Reproduce this calculation](examples/calculators/y-plus.json) with the first command below.

## Read notes on demand

v3.5.1 keeps 15 [topic notes](references/answers.md). Send one UTF-8 question on stdin to `python scripts/topic.py` from this directory. The host must invoke it. Read up to two topics plus one [joint decision and one check](references/cross-checks.md). The 26 joint decisions include five coupled fault paths. The 10 checks cover numerical inputs, units, settings and independent observations.

Use `--list` for the base headings, `--trace` for the selected keys, or `--json` for the topic IDs and excerpts. The local selector uses bilingual terms and combinations. It needs no project files and executes no user text. If the result is empty or the intent differs, select a heading manually. Split independent requests. Check the physical assumptions and report definitions in the actual model.

## Install

1. Extract the release archive. If using GitHub’s **Download ZIP**, rename the extracted folder to `fluent-cfd`. [SKILL.md](SKILL.md), `scripts/` and `references/` must sit directly inside it.
2. Back up any existing installation outside the skill search paths. Use one location from the [Codex skill guide](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills). For all projects, use `~/.agents/skills/fluent-cfd/`. For one repository, use `<repo>/.agents/skills/fluent-cfd/`. If your installation already uses `$CODEX_HOME/skills/fluent-cfd/` (often `~/.codex/skills/fluent-cfd/`), replace that copy in place to avoid duplicates.
3. Open a new conversation and mention `$fluent-cfd`. In Codex CLI, check `/skills` and restart the CLI if the skill does not appear.

The offline commands below use Python 3.10+ from the skill root. Keep project inputs and outputs outside the skill. Python and a local Fluent installation are separate requirements. Only live simulation needs the solver and a suitable license.

## Twelve offline examples

The nine [calculators](references/calculators.md) cover y+ and first-layer height, inlet turbulence, time step constraints, elapsed physical time, signed outlet flux, pressure bases and gradients, sector flows, dimensionless groups and inflation layers. Two [analyzers](references/analysis.md) evaluate convergence with balances and spatial refinement with GCI. The [study runner](references/studies.md) expands combinations, checks input hashes, resumes intact cases and writes a CSV. These examples need only the standard library. The calculators and analyzers accept a UTF-8 JSON file or `-` for stdin.

```sh
python scripts/calculators y-plus examples/calculators/y-plus.json
python scripts/calculators turbulence examples/calculators/turbulence.json
python scripts/calculators time-step examples/calculators/time-step.json
python scripts/calculators flow-time examples/calculators/flow-time.json
python scripts/calculators reverse-flux examples/calculators/reverse-flux.json
python scripts/calculators pressure examples/calculators/pressure.json
python scripts/calculators sector examples/calculators/sector.json
python scripts/calculators dimensionless examples/calculators/dimensionless.json
python scripts/calculators inflation examples/calculators/inflation.json
python scripts/analysis convergence examples/analysis/convergence.json
python scripts/analysis grid examples/analysis/grid.json
python scripts/study.py plan examples/study/velocity.json
python scripts/study.py run examples/study/velocity.json --out ../runs/velocity
```

Rotation limits the example time step to about 92.59 μs. The fine-grid GCI in the spatial example is about 0.1031%. The study evaluates six combinations in `../runs/velocity/summary.csv`. Read the outcome separately from process or job completion. Replace all sample assumptions and thresholds with project inputs.

For mixed evidence, run `python scripts/analysis convergence examples/analysis/partial-history.json`. The expected result is `CRITERIA_FAILED` with the incomplete pressure check listed separately. Run `python scripts/analysis grid examples/analysis/grid-limits.json` to compare fine-pair change and GCI independently. See [output compatibility](references/analysis.md#partial-history-and-evidence).

## Saved case and data

Use [the offline reader](references/offline-inspection.md) with h5py and NumPy. Replace `../project` with a local project directory containing both files and choose a new output name. See the [elbow regression record](examples/offline/elbow1.json) for the example source, checksums and expected values. Solver binaries and input cases are not bundled.

```sh
python scripts/inspect_case.py ../project/elbow1.cas.h5 --data ../project/elbow1.dat.h5 --zone wall --export-y-plus ../project/wall.json --json
python scripts/calculators y-plus ../project/wall.json
```

Check zone identity, field coverage and weighting. Confirm file provenance separately. A snapshot cannot establish convergence. Use normalized monitor tables for convergence. Transient inner checks apply to a single physical step.

## Preflight and tests

```sh
python scripts/audit_environment.py --json
python scripts/mcp_catalog.py examples/mcp/catalog.json
python scripts/validate_case_contract.py assets/case-contract.template.json --draft --json
python scripts/validate_case_contract.py assets/transient-contract.template.json --draft --json
python -B -m unittest discover -s tests
```

These commands perform no live solver work. For a standard-library-only test run use `python -B -m unittest discover -s tests`. Tests for missing HDF5 dependencies are skipped. Set the environment variable `FLUENT_ELBOW_EXAMPLE` to the local folder containing the official files to include the optional end-to-end check. The MCP example is a synthetic catalog. Review [environment](references/environment-and-versioning.md), [interfaces](references/pyfluent-mcp.md) and [case contracts](references/case-contract.md) before running. Validate completed project contracts without `--draft`.

The [session helper](references/session-tools.md) protects an attached case before replacement. The [controller](references/controlled-solve.md) requires a prepared PyFluent solver and a case-specific observation callback. Dispatch deadlines cannot interrupt a blocking call. For live studies supply a trusted Python worker. Verify solver, license and session compatibility independently. Apply the [evidence criteria](references/validation-checklist.md) before making an engineering claim.
