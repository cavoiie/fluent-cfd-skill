# Multiphysics Workflows

Load only the sections relevant to active models. Every added equation requires inputs, initialization, stability controls, conservation checks, and validation evidence.

## Separate two-way feedback from a configuration error

Identify the source, the receiver and the measured quantity, including phase, direction and sampling time. Check a short interval just before the first invalid state. Test one link at a time in a copy with the same initial state and output cadence. Distinguish a diagnostic simplification from the model to be reported.

| First symptom | Controlled comparison | Evidence to keep |
|---|---|---|
| Motion and load jump | Fixed body, then prescribed small motion, then feedback | Force surface, direction, depth, structural state per body, callbacks per physical step, grid connection and quality before the jump |
| Air reaches a controlled intake | Hold a mild drive and vary submergence or local approach conditions separately from feedback gain | Liquid phase flux, local interface and vortex, time of first gas entry, actuator and inventory |
| Thermal wall mismatch | Check a known one-dimensional conduction path before restoring contact and radiation | Actual coupled zones, wall pair, heat rates on each side, temperature drops, storage and heat sources |
| Transfer runs away | Test one cell or small closed region against known sensible and latent heat changes | Local pressure, saturation state, source signs, phase masses, energy residual and time scale |
| Scalar source destabilizes the field | Known constant source, then variable feedback with the same volume | Integrated source, scalar inventory, boundary terms, units, linearization and first out-of-range cell |

If a simpler run fails in the same way, investigate the common part before changing the coupling. If only the feedback run fails, examine lag, exchange order, scaling, repeated state updates and sensitivity to the physical time step. The comparison prioritizes causes. It does not uniquely identify them. For short answers select a [focused note](cross-checks.md).

## Heat Transfer and Radiation

- Verify fluid and solid temperature-dependent properties across the expected range.
- Check conjugate interfaces, contact resistance, wall thickness, heat sources, and sign conventions.
- Select radiation model from optical thickness, participating media, geometry, wavelength needs, and temperature range.
- Monitor total heat input/output, interface heat continuity, wall heat flux, bulk temperature, and energy imbalance.
- Check thermal boundary-layer and solid conduction mesh sensitivity.

## Rotating Machinery

- Distinguish moving reference frame, mixing plane, sliding mesh, moving wall, and actual mesh motion.
- Verify rotation axis, origin, direction, angular speed, reference frame of boundary values, interfaces, and torque sign.
- Resolve blade-passing time scales for transient interaction and average over adequate revolutions.
- Monitor torque, pressure ratio, mass flow, efficiency definition, and periodicity.

## Multiphase

- Define phase inventory, morphology, volume-fraction range, property models, and expected observable.
- Choose VOF, mixture, Eulerian, DPM, wet steam, cavitation, or film model from physical assumptions, not convenience.
- For VOF, define interface scheme, interface Courant control, compressive treatment, surface tension/contact angle, and initialization.
- For Eulerian/mixture, define drag and other interphase closures with validity evidence.
- For DPM, define injection statistics, tracking time step, one-way/two-way coupling, turbulence interaction, wall fate, and mass loading.
- Monitor each phase balance, bounded volume fraction, interface behavior, and model-specific sources.

## Species, Reaction, and Combustion

- Verify mechanism, thermodynamics, transport, mixing/chemistry assumptions, ignition, and stiffness treatment.
- Check mass-fraction sum, elemental balance, heat release, temperature bounds, residence time, and pollutant-model validity.
- Do not accept a converged flame solely because residuals are low; compare flame position, temperature, pressure, species, and global balances.

## Dynamic and Overset Mesh

- Verify motion law, remeshing/layering/smoothing criteria, overset connectivity, orphan cells, conservation, and minimum quality throughout motion.
- Run motion-only checks before coupled solving when possible.
- Stop immediately on negative volume or invalid overset connectivity.

## Motion checks

[Motion callbacks](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_udf/flu_udf_DynamicMeshDEFINE.html) distinguish rigid-zone velocities from node deformation. Keep shared nodes, edges, interface pairs and adjacent volume zones consistent. Repeated calls within a physical step must not compound a prescribed displacement. Use a verified reference map, avoid double updates and recheck node identity when remeshing. [Mesh motion previews](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_ug/flu_ug_sec_dynamic_using.html) change the mesh. Preserve the initial state, preview on a copy and check the entire path and minimum volumes before coupling.
