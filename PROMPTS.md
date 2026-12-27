# Example prompts

[简体中文](PROMPTS.zh-CN.md) · [Overview](README.md)

## Brief questions

Attach the available project evidence and ask “Can these layers fit?”, “Is the step small enough?”, “Can we accept this run?” or “Has it stalled?”. The [worked examples](references/short-requests.md) explain how to handle missing evidence. The longer prompts below can be used to request specific deliverables.

## Elapsed time and return flow

> The solver resumed at 1.2 s and accepted 2, 3 and 5 ms steps. The cap is 20 iterations per step. What is the new Flow Time? Can I predict the step count to advance a full second?

> Three outlet faces carry +0.09, −0.01 and 0 kg/s in an outward-positive convention. Their areas are 0.1, 0.8 and 0.1 m². How much flow returns, and what evidence is missing before I decide to extend the domain?

## Wall mesh

> Use $fluent-cfd to estimate Re and the first layer for a fully developed smooth round pipe with 25 mm diameter, 2 m/s bulk speed, 1000 kg/m³ density, 1 cP viscosity and target y+ of 1. Give both centroid distance and full height. Use the height with 15 layers and 1.2 growth to find the last layer and total thickness.

## Inlet turbulence and time scales

> Use $fluent-cfd for k, ε and ω from 10 m/s, 5% intensity and a 7 mm length scale. In the rotating zone use 1800 rpm, six blades, at most 1 degree per step and at least 30 samples per blade passage. Also check a flow-aligned cell of 2 mm at a local relative speed of 4 m/s and CFL 1. Give every time constraint and a step verification plan.

## Offline inspection

> Use $fluent-cfd to check [case] and [data] without launching Fluent. Verify zone types and actual y+ coverage. For each wall give extrema, mean, fraction in [range], weighting method and missing evidence.

## Convergence and grid checks

> Use $fluent-cfd with [contract], [CSV histories] and [transcript]. Identify restarts or changes of discretization. Test residuals, pressure-drop drift, mass conservation, field bounds and warnings. Suggest one controlled recovery test if a criterion fails.

> Use $fluent-cfd to compare [three grid runs]. Check convergence, setup and extraction consistency. Calculate observed order, extrapolation and fine-grid GCI where justified. Explain what limits the conclusion.

## Parameter study

> Use $fluent-cfd to plan and run the offline Re and Ma study for speeds 5, 10 and 15 m/s and diameters 25 and 50 mm. Use 1.2 kg/m³ density, 1.8e-5 Pa·s dynamic viscosity and sound speed 343 m/s. Keep per-case results and a CSV in [directory]. Resume intact work.

## Plan or execute

> Use $fluent-cfd for a read-only review of [case] for [quantity and accuracy]. Check units, mesh, properties, boundaries, models, wall treatment and acceptance evidence. Identify material gaps without starting Fluent.

> Use $fluent-cfd to execute [completed contract] in [trusted interface]. A new independent session is authorized. Check version and license implications first. Preserve existing work. Run the bounded trial and continue in batches only with passing evidence. Stop and check state on error or timeout. Save checkpoints and monitors, and close only the session created here.
