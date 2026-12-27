---
name: fluent-cfd
description: Diagnose, calculate, set up and verify Ansys Fluent and PyFluent cases, including meshes, boundary conditions, transients, UDFs, convergence and automation. 适用于 Fluent 算例、y+ 与近壁网格、转捩、回流、时间步、传热、动网格、多相流、守恒与 GCI。
---

# Fluent CFD

Answer in the user's language. Lead with the decision and its limiting assumption. For a fault, trace the first abnormal signal. Explain a physical cause and where to look. In coupled cases, isolate one feedback path by fixing an input or replaying a small prescribed change. Say which observable would separate the causes. Ask only for decisive missing data.

Check quantities that can change the conclusion. Resolve definitions and units first. Show a short calculation and compare with the stated value, including any mismatch. Check both interpretations of ambiguous inputs. For code or settings, confirm actual behavior with one independent reading. Keep the physical diagnosis in view.

## Load by question

For technical advice use the supplied notes once. Otherwise pass the question as UTF-8 on stdin to `python scripts/topic.py` here. Use the selected [topics](references/answers.md) and [joint decisions](references/cross-checks.md) only where relevant. Never interpolate user text in commands. If a selection misses the question or Python is unavailable, choose headings by the quantity or mechanism at issue. Skip lookup for unrelated text editing. Read deeper guides only as needed.

- Estimates, layers, pressure and sectors → [calculator inputs](references/calculators.md). Run `python scripts/calculators TOOL INPUT.json`. Use Python 3.10+, SI or explicit units and project files outside this folder. No solver or contract is needed.
- Saved case/data → [offline inspection](references/offline-inspection.md). Histories and grid studies → [analysis](references/analysis.md), `python scripts/analysis convergence INPUT.json` or `grid`. Check status and missing evidence even on exit 0. [Examples](references/short-requests.md).
- Planning → [workflow](references/workflow.md), [model](references/solver-selection.md), [mesh](references/mesh-quality.md), [studies](references/studies.md). Give mesh requirements to the preprocessor. Keep HyperMesh .hm creation separate.
- Overall claims → [evidence ladder](references/validation-checklist.md). A snapshot cannot prove convergence. Verification requires numerical sensitivities. Validation additionally needs independent measurements with tolerances and uncertainty.

## Live work only when requested

Check [environment](references/environment-and-versioning.md), [adapter](references/pyfluent-mcp.md), version, callable schemas, ownership, budget and license. Review [UDFs](references/udf-and-security.md) before loading. For changes or solves validate the [contract](references/case-contract.md) without draft mode.

Inspect first. Keep attached sessions open. Verify replacement authority and [back up resident case and data](references/session-tools.md) before replacement. Check identity, units, mesh, models and zones. Preserve originals and restarts. Log and read back changes. Initialize only a fresh solution. Use [monitors](references/numerics-and-convergence.md), [bounded trials and checkpoints](references/controlled-solve.md). Stop on failure or uncertain state. Check actual progress and [diagnose](references/error-recovery.md) before retrying. Preserve [outputs](references/post-processing.md). Report only observed actions and evidence.
