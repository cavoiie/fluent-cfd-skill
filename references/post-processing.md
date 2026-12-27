# Post-Processing Evidence

Define outputs from the objective and acceptance contract before plotting.

## Provenance

Every exported value or image must identify case/data checkpoint, Fluent version, variable, units, reference frame, surface/volume definition, averaging method, time/cycle range, and display range. Do not use auto-scaled contours to compare cases unless identical limits are recorded.

## Evidence for full case assessments

- Case/data or restart artifacts.
- Transcript and settings/change manifest.
- Residual and objective-monitor histories in machine-readable form.
- Mass and active-equation balance reports.
- Mesh-quality and y+ reports where applicable.
- Objective tables with units and sign conventions.
- Contours/vectors/streamlines needed to explain the result.
- Verification and validation comparisons with a stated scope and acceptance decision.

## Extraction Rules

- Use report definitions for reproducible integral quantities.
- State area-, mass-, flow-, volume-, time-, phase-, or density-weighting explicitly.
- Verify surface orientation and force/torque axes.
- Avoid screenshots as the only numerical record; export tables or CSV data.
- For transient results, state the retained interval, any excluded startup period, sample interval, cycle or effective sample count and uncertainty. Retain startup for startup objectives.
- Preserve consistent camera, clipping, colormap, and range for comparisons.

Check extrema for isolated bad cells and compare integrated quantities against balances before interpreting visual patterns.

## Cross-check derived values

For Nu, verify the wall side, thermal conductivity convention, length, temperature normalization, flux contribution and averaging. The [2025 R2 reference list](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_ReferenceValues.html) has no independent thermal conductivity input. Compare a nonzero facet value by evaluating hL/Nu against the property used. For a rotating axis use the signed projection of moment about the actual axis and angular velocity in rad/s, then check the power balance.
