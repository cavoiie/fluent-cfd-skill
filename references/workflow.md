# From the engineering question to a Fluent run

Establish what the user wants to know, such as a pressure loss at a specified flow rate. For standalone calculations collect only the quantities that determine the answer. For a full case collect the following.

| Decision | Evidence to capture |
|---|---|
| Quantity and accuracy | Surfaces, direction, area or mass weighting, time window, units, uncertainty and tolerance |
| Geometry and physics | Scale, dimensionality, motion, interfaces, symmetry, regimes and dominant time scales |
| Materials | State, density and viscosity laws, thermal and phase properties and provenance |
| Boundaries | Zone names, types, profiles, sign convention, pressure reference, temperature and turbulence |
| Numerical checks | Cell quality and resolution, convergence histories, balances, field bounds and sensitivity plan |
| Independent comparison | Matched experimental conditions, instrumentation and uncertainty when available |

## From inputs to checks

1. Choose characteristic scales in [calculators](calculators.md). Use dimensionless numbers as evidence for model selection. Document the inlet turbulence basis. Couple a wall target to a physically justified shear estimate and a feasible inflation stack. Compare the estimated step to every applicable physical limit.
2. Copy the matching [contract template](case-contract.md) into the project. Keep provisional choices visible. Specify primary monitors, equations and caps before execution. For [multiple cases](studies.md), keep all unvaried assumptions and extraction definitions consistent.
3. Inspect available [case and data files](offline-inspection.md). If only logs or tables exist, analyze those directly. For solver changes follow the [session sequence](pyfluent-mcp.md) first. Protect existing work before loading, configuring or initializing. Restart from the intended solution when continuing.
4. Record all changes and check each through readback. Complete a short [bounded run](controlled-solve.md). Review warnings, field bounds, residuals, monitors and balances before proceeding.
5. Compare actual wall y+ by zone against the chosen treatment. Run [convergence and grid analysis](analysis.md) and time-step checks where relevant. Compare measurements separately against [validation criteria](validation-checklist.md). Identify the files supporting each conclusion and any remaining limits.
