# Turbulence and Wall Treatment

Choose turbulence model, near-wall treatment, and wall mesh as one coupled decision. Use the [inlet turbulence and y+ calculators](calculators.md) with project inputs. Check solved fields using [verified wall coverage](offline-inspection.md).

## Selection Basis

- Establish Reynolds number range, transition likelihood, separation, curvature, swirl, anisotropy, buoyancy, compressibility, roughness, and required outputs.
- Spalart-Allmaras can be efficient for predominantly attached external aerodynamic boundary layers.
- k-epsilon variants are robust for many fully turbulent free-shear and internal flows; wall treatment and adverse gradients remain important.
- k-omega SST is a common candidate for adverse pressure gradients and separation, but is not an automatic best model.
- Reynolds-stress models can address anisotropy, swirl, curvature, and secondary flows at increased cost and convergence sensitivity.
- Transition models require appropriate freestream turbulence, wall resolution, and transition-sensitive validation.
- LES, DES, SAS, and related scale-resolving methods require transient resolution, domain/time-span adequacy, resolved-turbulence evidence, and statistical convergence.

Check official documentation for model options in the detected Fluent version. Record curvature, production limiter, compressibility, buoyancy, transition, and roughness corrections explicitly.

## Near-Wall Contract

Do not use a universal y+ rule. Record the selected Fluent near-wall treatment and its documented target range. The contract must include:

- Target and permitted y+ distribution by wall zone.
- First-cell height estimate and assumptions.
- Inflation/prism count, growth ratio, total thickness, and coverage.
- Wall roughness model and whether roughness height is compatible with first-cell placement.
- Thermal boundary-layer requirements for heat-transfer objectives.

After an initial solution, calculate y+ distributions and compare them with the chosen treatment. Refine or change treatment for physical reasons; do not merely relabel the model.

## Inlet Turbulence

Derive intensity, length scale, hydraulic diameter, viscosity ratio, k/epsilon, or k/omega from geometry and upstream flow evidence. Record formulas and assumptions. Defaults without provenance are not accepted for turbulence-sensitive claims.

## Comparison Discipline

When comparing turbulence models, hold mesh, boundary conditions, numerics, averaging window, and objective extraction constant where possible. Require wall-resolution compatibility for every model and compare against independent evidence.

## Choosing a near-wall treatment

For ε-based models compare both the wall-adjacent location and the expected flow. An equilibrium log layer can support standard wall functions. Significant pressure gradients may favor a non-equilibrium treatment where its assumptions hold. Separation or wall heat transfer may require more resolved near-wall structure.

Enhanced wall treatment blends a two-layer formulation with enhanced wall functions. Menter–Lechner modifies the near-wall k equation with a source term. Reduced sensitivity to a change in first-cell location leaves uncertainty in the wall gradients. Aim for first-cell center y+ around 1 when resolving the viscous sublayer. Check coverage across critical patches, the number of layers resolving the boundary layer, and the change in drag, separation or heat transfer on refinement. A single threshold or wall mean cannot certify resolution.

See [Fluent theory for ε-based models](https://ansyshelp.ansys.com/public/views/secured/corp/v252/en/flu_th/ch04s18s02.html) and [mesh requirements](https://ansyshelp.ansys.com/public/views/secured/corp/v252/en/flu_ug/flu_ug_GridQuality.html).

## Internal transition and wall evidence

For a round pipe Re = 4ṁ/(πμD). At fixed mass flow and viscosity, a contraction increases Re. Check upstream history, local acceleration, disturbances and available development length. Fully developed channel and pipe flow with no free stream is outside the range of the four-equation Transition SST model. Distinguish this model from SST with an intermittency option. Check correlations for the target regime, resolve the wall and compare segment pressure loss and velocity profiles. See [Fluent 2025 R2 model selection](https://ansyshelp.ansys.com/public/views/secured/corp/v252/en/flu_ug/flu_ug_sec_turb_choosing.html).

For laminar flow choose layer spacing by convergence of wall gradients and the objective, without a turbulence wall-function target. At an ideal shear-free wall the friction-velocity definition yields zero y+. Check face values and the display interpolation before interpreting a shared edge. Diagnose separation on the relevant solid surface, then repeat with local refinement or physical time integration at unchanged boundaries. Compare separation location and load. See [surface data](https://ansyshelp.ansys.com/public/Views/Secured/corp/v261/en/flu_ug/flu_ug_nodecellvalues.html).
