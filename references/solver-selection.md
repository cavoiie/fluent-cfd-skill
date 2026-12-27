# Solver and Model Selection

Use the simplest model that resolves the objective physics and can be checked against evidence. Record rejected alternatives and why they were rejected.

## Regime Map

Calculate or bound the relevant nondimensional groups before selection: Reynolds, Mach, Prandtl, Rayleigh/Grashof, Froude, Weber, Strouhal, and rotational Reynolds numbers as applicable.

- Pressure-based is suitable for most incompressible and many compressible cases. Do not reject it solely because Mach number is nonzero.
- Density-based is a strong candidate for shocks, strong wave coupling, and high-speed compressible flow. Compare stiffness, boundary formulation, and available validation evidence.
- Steady is acceptable only when the physics and objective admit a stationary solution. Persistent physical oscillation is not a convergence defect to suppress.
- Transient is required for time-resolved moving geometry, vortex shedding, startup, interface evolution, unsteady reactions, or waveform/statistical objectives.

## Physics Decisions

- Energy: activate for heat transfer, compressibility, buoyancy with thermal density variation, radiation, conjugate heat transfer, or temperature-dependent properties.
- Density: choose constant, ideal gas, incompressible ideal gas, real gas, Boussinesq, or tabulated behavior from the actual pressure/temperature range.
- Gravity: define magnitude, coordinate direction, reference density, and operating-pressure convention.
- Turbulence: use `turbulence-and-wall-treatment.md`; do not choose independently of wall mesh.
- Rotating machinery: separate rotating reference frames, moving walls, mesh motion, and blade-passing transients.
- Multiphase/species/reaction/radiation: use `multiphysics.md`; each requires additional conservation and stability criteria.

## Selection Record

For each active model record:

- Physical phenomenon represented.
- Assumptions and validity range.
- Required material and boundary inputs.
- Mesh and time-step implications.
- Objective quantity affected.
- Independent check or sensitivity test.

Reject unnecessary complexity when its inputs or validation evidence are unavailable. Do not use model changes as a convergence treatment without a physical hypothesis.
