# Boundaries, Zones, and Interfaces

Map every Fluent zone to a physical role and contract entry. Unmapped or unexpected zones block automatic mutation.

## General Audit

- Record zone name, ID, type, adjacent regions, area, orientation, and expected physical role.
- Verify every dimensional input with value, unit, reference frame, spatial profile, time dependence, and provenance.
- Distinguish gauge from absolute pressure and record operating pressure.
- Avoid over-constraining the domain with incompatible flow-rate and pressure specifications.
- Set all backflow quantities required by active energy, turbulence, species, and phase models.
- Check domain extent so far-field and outlet boundaries do not contaminate the objective.

## Boundary Selection

- Velocity inlet: use for known velocity vector/profile; ensure it is compatible with compressibility and expected pressure response.
- Mass-flow inlet: use for known total flow; verify density treatment and whether per-zone or total flow is intended.
- Pressure inlet/outlet: distinguish static and total quantities, direction, supersonic inputs, backflow state, and operating-pressure convention.
- Outflow: avoid for compressible, recirculating, multiphase, or strongly developing outlet flow unless justified.
- Wall: verify slip/no-slip, roughness, motion frame, shear, thermal condition, radiation, species flux, and coupled shadow behavior.
- Symmetry/axis: require actual geometric and physical symmetry and correct axis placement.
- Periodic: verify topology, rotational/translational mapping, phase shift, and pressure-drop or mass-flow formulation.
- Interface: verify conformal/non-conformal pairing, orientation, conservative transfer, rotating/sliding behavior, and contact resistance where applicable.
- Porous/fan/jump: document coefficient source, coordinate direction, velocity basis, and validation range.

## Read-Back Tests

After writing boundaries, query and compare all critical values against the contract. Compute expected total inlet flow or pressure level from a simplified estimate where possible. A successful API call without matching read-back is not acceptance.

Treat sustained reversed flow as evidence to investigate, not an error to suppress. Determine whether it is physical, whether backflow data are meaningful, and whether the outlet is misplaced.

## Pressure outlet return flow

Backflow state applies locally where an outlet admits flow. Plot the outward normal velocity, split signed mass rates into [inflow and outflow](calculators.md#reverse-flux), and check how both evolve from startup. For compressible cases check the local normal Mach number, backpressure, shocks and separation. The main stream Mach number alone cannot classify every face.

Prevent Reverse Flow temporarily puts artificial walls on affected faces. This can change a recirculation path and outlet flux. Leave it off for diagnosis. Compare an extended outlet if the boundary intersects a wake. Verify the quantities of interest without the constraint before relying on the result.

For an open vessel use the actual incoming air, composition, temperature and phase fractions. Estimate turbulence from the external environment and opening. Use a baffle length only if evidence links it to the incoming eddies. For a sensitivity test bracket the intensity and length or viscosity ratio with plausible external values and compare reverse mass, surface motion and torque. Do not infer incoming turbulence from the whole tank average.

See [Fluent pressure outlet boundary conditions](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_bcs_sec_bound_cond.html).

## Translational periodic pressure drop

For a fully developed repeating field use the same interval for Δp and L. If Δp is upstream minus downstream pressure, dp/ds = −Δp/L. Match the periodic translation length, direction and sign in the installed version. Test by recovering the specified mass flow or equivalent friction. A periodic field can have a separate linear driving term. Constant pressure offsets cancel in a difference at fixed properties. Absolute pressure can still change density and phase state. Check solver limits on nonzero driving, variable density and multiphase flow in [Periodic Flows](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/flu_ug/flu_ug_sec_periodic.html) and [Operating Pressure](https://ansyshelp.ansys.com/public/Views/Secured/corp/v251/en/flu_ug/flu_ug_sec_op_press.html).

## Pressure and sector checks

Use the [datum calculation](calculators.md#pressure) at fixed location and pressure type. If the operating pressure increases by δ, all corresponding gauge inputs must decrease by δ to hold absolute pressure fixed. Check initial and backflow data too. Gravity may add a hydrostatic correction. An incompressible ideal gas can use the operating pressure itself in density. Verify the model before asserting physical equivalence. For a periodic multiphase system, specify a constant gradient only where allowed, verify the separate pressure-based variable-density limitation, and check initial phase inventory and paired fluxes.

For a rotating sector, distinguish [integrated throughput](calculators.md#sector) from flux density and pressure rise. Use the test stations, sign, frame and averaging specified by the reference experiment. Avoid arbitrary multiples of diameter. Assess wake, reverse flow, end conditions and connecting duct losses by shifting the stations. Check [rotating frames](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_sec_mzrrf.html).
