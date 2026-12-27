# Offline CFD calculators

Run these commands from the skill directory with Python 3.10 or later. No Fluent session, installation or additional Python packages are needed. Use these helpers only for the matching task. Keep the input, result and physical assumptions together. None of the helpers writes solver settings.

```text
python scripts/calculators y-plus examples/calculators/y-plus.json
python scripts/calculators y-plus examples/calculators/wall-distribution.json
python scripts/calculators turbulence examples/calculators/turbulence.json
python scripts/calculators time-step examples/calculators/time-step.json
python scripts/calculators flow-time examples/calculators/flow-time.json
python scripts/calculators reverse-flux examples/calculators/reverse-flux.json
python scripts/calculators pressure examples/calculators/pressure.json
python scripts/calculators sector examples/calculators/sector.json
python scripts/calculators dimensionless examples/calculators/dimensionless.json
python scripts/calculators inflation examples/calculators/inflation.json
```

Supply one UTF-8 JSON object in a file or use `-` for stdin. Successful output has `ok=true`, `tool` and `result`. Invalid input yields `ok=false`, `error` and exit code 2. Examples use illustrative values. The requested accuracy, wall model, material state and relevant physical scales come from the project.

## Units

Supply SI numbers, including fractions for intensity, radians for angles and rad/s for angular speed. A dimensional scalar also accepts `{"value": 20, "unit": "mm"}`. A list of face values or areas contains numbers only. The converter recognizes the following case-sensitive units.

| Quantity | SI | Alternatives |
|---|---|---|
| Time | s | ms, us, µs, μs, min, h |
| Length | m | mm, cm, um, µm, μm, in |
| Speed | m/s | km/h, cm/s, mm/s |
| Density | kg/m3 | kg/m³, g/cm3 |
| Dynamic viscosity | Pa*s | Pa·s, mPa*s, cP |
| Kinematic viscosity and thermal diffusivity | m2/s | m²/s, mm2/s, cSt |
| Pressure or shear stress | Pa | kPa, MPa, bar, mbar, atm |
| Intensity | 1 | % |
| Angular speed, angle, frequency | rad/s, rad, Hz | rpm or deg/s, deg, kHz |
| Temperature difference | K | delta_degC |
| Surface tension, specific heat | N/m, J/(kg*K) | mN/m, kJ/(kg*K) |
| Gravity, expansion coefficient, conductivity | m/s2, 1/K, W/(m*K) | SI only |

For viscosity, specify either `kinematic_viscosity` ν or `dynamic_viscosity` μ with `density` ρ. Additional inputs such as shear stress and Weber number can require density even when ν is known. Use positive magnitudes unless zero is explicitly meaningful.

## y-plus

Choose `target_y_plus` using the selected near-wall treatment. Record the region and evaluate viscosity at the appropriate wall state. Pick one `method` from the table.

| Method | Required quantities beyond viscosity and target | Friction velocity uτ |
|---|---|---|
| friction_velocity | friction_velocity | supplied directly |
| wall_shear | wall_shear magnitude, density | √(τw/ρ) |
| skin_friction | velocity, skin_friction_coefficient | U√(Cf/2), using Cf = τw/(ρU²/2) |
| smooth_pipe | bulk velocity as velocity, diameter | U√(fD/8), Darcy fD = 0.3164 Re^(-0.25) |

The last method assumes a fully developed turbulent smooth round pipe with 4000 < Re < 100000. For rough walls, separation, jets and external flows use a justified local shear or Cf. `center_distance_m` is y = y⁺ν/uτ. `estimated_first_height_m` is 2y for a locally normal, centered prism. Supplying an existing `first_height` also estimates its y⁺. Recheck the solved wall field. For a known off-center normal prism supply `center_fraction` as the center distance divided by full height, strictly between zero and one. The default is 0.5. This fraction applies to both height estimation and its inverse. With an unknown cell shape, report only the wall distance and label any assumed height. See [short requests](short-requests.md).

For solved data use `method=distribution`, one `zone`, `zone_type=wall`, `coverage_verified=true`, and face `values`. Verify the wall type and actual stored field coverage before setting that flag. Offline FileSession labels and zero-filled arrays alone are insufficient. Preserve `field`, `phase`, `case_file` as source strings when available. Supply matching positive face `areas` in m² for area weighting. Without these the result is face-count weighted. For 2D or axisymmetric data use appropriate physical weights before interpreting an area fraction.

Optional `target_range=[low, high]` reports the fractions below, within (inclusive) and above. Provide `first_height` and `target_y_plus` together to scale a uniform first layer by target/mean assuming unchanged uτ and ν. An all-zero wall requires review. A mean can hide local failures, so check extremes and the out-of-band fraction by wall before remeshing.

Sources include [INL wall-function review, section 3.2](https://inldigitallibrary.inl.gov/content/uploads/50/2026/04/Sort_128991.pdf#page=58) and the [Blasius correlation, equation 2.207](https://content.publicatiereeksgevaarlijkestoffen.nl/documents/PGS2/PGS2-1997-v0.1-physical-effects.pdf#page=141).

## turbulence

Default `method=specified` takes `velocity`, `intensity` (0.05 or an explicit 5%) and either `length_scale` or `hydraulic_diameter`. The latter assumes a developed duct with ℓ ≈ 0.07 Dh. Use a measured or physically justified length scale for grids, obstructions and external turbulence. The optional `method=developed_pipe` takes `velocity`, `hydraulic_diameter` and viscosity. It estimates core I = 0.16 Re⁻¹⁄⁸ only for an assumed fully developed turbulent pipe. A Reynolds number alone cannot establish that upstream condition.

For isotropic inlet estimates, k = 1.5(UI)², ε = Cμ^(3/4) k^(3/2)/ℓ, ω = √k/(Cμ^(1/4) ℓ). The input `c_mu` defaults to 0.09. Use k and ε for a compatible k-ε model or k and ω for a compatible k-ω model. Confirm model-specific assumptions. For highly anisotropic, near-zero-mean or very high intensity flows use other evidence. This helper restricts I to (0, 1]. See [Fluent inlet turbulence specification, section 7.4.2.1](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_ug/flu_ug_bcs_sec_bound_cond.html).

## time-step

Supply one or more complete groups. `constraints_s` holds every candidate, `initial_step_s` the smallest and `limiting` its sources.

| Inputs | Candidate physical Δt |
|---|---|
| cell_size, velocity, cfl | CFL Δx/U, using local transport scales in the same direction |
| preceding group and sound_speed | CFL Δx/(U+a), allowing zero U for this estimate |
| frequency, samples_per_period | 1/(f N) |
| angular_speed, max_rotation | Δθ/Ω |
| angular_speed, blades, samples_per_passage | 2π/(Ω B N) for one rotor relative to a fixed probe |
| interface_speed, interface_cell_size, interface_cfl | Coᵢ Δxᵢ/Uᵢ |

Use the relevant relative velocity for moving grids. These estimates use one-dimensional transit times. Actual local fluxes, multidimensional waves, capillary or source-term limits may impose a smaller step. An implicit scheme can be stable with inadequate temporal accuracy. Verify step sensitivity with the same objective and physical time interval. Three samples is a minimum input check only. Resolve the actual waveform and harmonics. Keep pseudo-time controls and physical time steps distinct. See [Fluent time-dependent calculations](https://ansyshelp.ansys.com/public/Views/Secured/corp/v252/en/flu_ug/flu_ug_sec_solve_calc_time.html).

## dimensionless

Use one consistent set of characteristic scales per call. `velocity` U and `length` L are required only by the applicable groups. Supply viscosity as above, plus optional `sound_speed` a, `frequency` f, `surface_tension` σ, `gravity` g, `expansion_coefficient` β and `temperature_difference` magnitude ΔT. For α use `thermal_diffusivity` or `conductivity`/(ρ × `specific_heat`). Work with magnitudes and separately assess stable versus unstable stratification.

| Keys returned when inputs suffice | Definition |
|---|---|
| Re, Ma, St | UL/ν, U/a, fL/U |
| Fr, We | U/√(gL), ρU²L/σ |
| Pr, Pe | ν/α, Re Pr |
| Gr, Ra | gβΔT L³/ν², Gr Pr |

The [University of Iowa dimensional analysis notes](https://stern.lab.uiowa.edu/sites/stern.lab.uiowa.edu/files/2026-10/Chapter5-ME5160-2026.pdf#page=20) list common groups. The squared Froude convention there equals Fr² here. Record the velocity, length and property state used for each engineering comparison.

## inflation

Supply exactly three of `first_height` h, integer `layers` n, `growth_rate` r ≥ 1 and `total_height` H. For a geometric stack the last layer is h r^(n−1) and H = h(rⁿ−1)/(r−1), or n h for uniform layers. The inverse layer-count mode rounds up to reach the specified height and returns both requested and actual thickness. One layer cannot determine a growth rate. Check truncation, gaps, last-to-core transition and achieved coverage after meshing. See [Ansys prism growth laws](https://ansyshelp.ansys.com/public/Views/Secured/corp/v251/en/icm_help/imesh_globalprism.html).

## Flow time

Use `flow-time` with the [fixed-step example](../examples/calculators/flow-time.json). Supply `step_s` and a nonnegative integer `steps`, or supply only a nonempty `step_sizes_s` time series for the steps taken. The series accepts seconds or time value/unit pairs. Exclude failed steps, rejected attempts, repeated intervals and pseudo-time iterations. Planned step counts only predict a duration. Compare the measured start and end Flow Time for accepted steps.

- `duration_s` is the sum of step sizes. `end_time_s` adds optional `start_s` (default 0). One µs × 10,000 advances 0.01 s. An optional positive integer `max_iterations` of 20 gives an upper bound of 200,000 inner iterations. Early convergence can reduce this number. There is no wall-clock prediction.
- `target_duration_s` is an interval **from the supplied start**. For a target absolute time subtract the start first. A fixed step uses the first whole step reaching or crossing the target. At 1 μs a 1 s interval needs 1,000,000 steps in total or 990,000 more after 10,000. With unknown future steps, `additional_steps` is null until the interval is met.
- For `{"start_s":1.2,"step_sizes_s":[0.002,0.003,0.005],"target_duration_s":1}` the end is 1.21 s and 0.99 s of the requested interval remains.

## Reverse flux

Use `reverse-flux` with the [three-face example](../examples/calculators/reverse-flux.json). Each entry of `outward_kg_s` is a signed **integrated** face mass rate, outward positive. Confirm the export sign first. Negate an inward-positive export. Convert signed normal mass flux density to kg/s by multiplying by physical face area once. Keep one boundary side, phase, time and frame. Never multiply an already integrated rate by area.

The outputs are positive outflow, positive reverse magnitude, signed net outflow, gross throughput and `reverse_fraction_of_gross` = reverse / (outflow + reverse). With zero throughput that fraction is null. A zero face counts in total area. Only matched positive `areas_m2` produce `reverse_area_fraction`. The example has 0.09 kg/s outward, 0.01 inward, 0.08 net outward, 10% of gross returning and 80% of area reversing. Preserve the time series and check the [outlet physics](boundary-conditions.md#pressure-outlet-return-flow) before changing any boundary.

## pressure

Use `method="datum"` with an explicit `operating` (nonnegative) and exactly one of `absolute` (positive) or `gauge` (signed). Supply `new_operating` for a second reference. Keep the physical location and pressure type fixed. For 2.4 bar absolute and 101325 Pa operating, the gauge reading is 138675 Pa. With 240 kPa operating it is 0 Pa. Compare the two reconstructed absolute readings. Instrument gauge data need the instrument reference first. Gas density and phase state require separate verification. Check [the solver conventions](boundary-conditions.md).

Use `{"method":"gradient","span":1.5,"drop":180,"repeat_length":{"value":200,"unit":"mm"}}` for a fully developed linear trend. The drop is upstream minus downstream along the specified direction. Here dp/ds is −120 Pa/m and the repeated length accounts for 24 Pa. Signed pressure rise is allowed as a negative drop. Never extrapolate inlet or fitting losses. Check the periodic axis, solver sign and model limitations separately.

## sector

Use `{"sectors":8,"flow":3.2,"basis":"full","unit":"kg/s"}` for eight equal repeating sectors. This gives 0.4 kg/s through a 45° sector. Switch `basis` to `"sector"` to recover the full machine from one modeled passage. Supply the count of equal **modeled sectors**, which need not be the blade count. Allowed integrated units are kg/s, m3/s and m³/s. Reverse direction keeps a negative sign. Keep the station and thermodynamic state fixed. Check whether a report already scales to the full machine. Never multiply pressure rise by sector count.
