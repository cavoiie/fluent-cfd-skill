# Mesh Quality

Use this reference to assess a Fluent mesh and to define requirements for a meshing preprocessor. This skill does not generate HyperMesh `.hm` meshes.

## Mandatory Checks

1. Run Fluent mesh check and require no negative cell volumes or invalid connectivity.
2. Verify coordinate extents, scale, dimensionality, zone topology, interfaces, and face orientation.
3. Report worst, average, distribution, count, and location for orthogonal quality and skewness. Include aspect ratio, size change, face warp, and cell-type-specific metrics where relevant.
4. Inspect poor cells relative to expected shocks, interfaces, boundary layers, jets, separation, heat sources, and rotating interfaces.
5. Verify local resolution against the objective quantity, not only global cell count.

Official general guidance states that minimum cell orthogonal quality should be above 0.01 and, for most triangular/tetrahedral flows, maximum skewness should generally remain below 0.95, with averages significantly better. These are minimum heuristics, not universal acceptance limits:
https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_GridQuality.html

Set stricter contract limits when gradients, interfaces, accuracy, or solver sensitivity require them. Do not use both orthogonal quality and non-orthogonality without defining the metric and conversion.

## Boundary Layers

Use [inflation and first-layer estimates](calculators.md) to specify the stack. Before solving, define the following.

- Target y+ policy tied to the turbulence model and wall treatment.
- First-cell height calculation and fluid-property state used.
- Number of prism/inflation layers, growth ratio, total thickness, and coverage.
- Whether layers span the expected velocity and thermal boundary layers.
- Collision, truncation, abrupt transition, and high-skewness locations.

After the smoke test, report area-weighted and extrema y+ by wall zone. Recalculate first-cell assumptions if solved density, viscosity, or wall shear differs materially.

## Independence and Adaptation

Define refinement regions and a comparison quantity before generating meshes. Keep topology and setup controlled across levels. Use at least two levels for a sensitivity indication and three for [observed-order or GCI analysis](analysis.md). Report cell counts, characteristic sizes, objective changes, and convergence quality on every level.

Do not claim mesh independence because a single mesh passes quality checks.
