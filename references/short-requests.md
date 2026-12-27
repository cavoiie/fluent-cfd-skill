# Short Fluent requests

Use this page only for the branch that matches the request. The values below illustrate the workflow. Take actual inputs and acceptance limits from the project. Respond in the user's language. Use the simplest answer that addresses the decision.

## Select the job

| User asks | Start with | Stop when |
|---|---|---|
| “首层填多少？” | Check the target, fluid state, available shear estimate and layer geometry. | Report center distance, full height and any unresolved assumption. |
| “这个壁面合格吗？” | Check the zone and field coverage, then apply the project's weighting. | Decide the wall metric or state which missing faces could change it. |
| “这个步长行吗？” | Identify relevant physical scales and separate local and inlet velocities. | Bound the trial step, name missing constraints and propose a comparison. |
| “能交了吗？” | Identify the objective and scope. Read existing evidence before asking for inputs. | State the earliest confirmed blocker, other independent checks, gaps and next observation. |
| “程序卡了吗？” | Check solver identity, counters, output cadence, last files and driver connection. | Explain the evidence and remaining uncertainty. A diagnosis does not authorize mutation. |
| “帮我转一下这个 CSV 的编码” | Use ordinary file handling if no CFD interpretation is requested. | Preserve values. Avoid attaching to a session or asking for a case contract. |

## First layer and coverage

The [wall calculator](calculators.md#y-plus) estimates distance to a cell center. The example below uses a wall-normal prism where the center is 45% of the full height.

```json
{"method":"friction_velocity","friction_velocity":0.2,"kinematic_viscosity":0.000001,"target_y_plus":1,"center_fraction":0.45}
```

This gives 5 μm to the center and about 11.11 μm full height. For a stack calculate the outermost height and total thickness. Compare both walls with the gap and required core before meshing. If viscosity is missing, thickness ratios can still be computed from layer count and growth. Verify achieved spacing and the solved y+ field.

For a solved wall, compare the fraction using the specified physical weights. With known total area A, known in-band area B and unobserved area M, the true fraction lies in [B/A, (B+M)/A]. For a requirement ≥ t, the lower bound at least t settles a pass and an upper bound below t settles a failure. Otherwise request the missing field. Keep partial coverage visible in all three cases. Never set `coverage_verified=true` for a partial export. A measured zero and a zero-filled placeholder have different meanings.

## Inlet and transient estimate

For “SST 入口和步长怎么设？” with the data from the [inlet](../examples/calculators/turbulence.json) and [time-step](../examples/calculators/time-step.json) files, the two speeds serve different purposes. Use 10 m/s with 5% and 7 mm for inlet turbulence. Use the local relative 4 m/s for convection. The [calculator](calculators.md#turbulence) returns k ≈ 0.375 m²/s² and ω ≈ 159.72 s⁻¹ for the chosen pair. Use ε only when the model or request calls for it. Check the active [Fluent turbulence specification](https://ansyshelp.ansys.com/public/Views/Secured/corp/v242/en/flu_ug/flu_ug_bcs_sec_bound_cond.html).

```json
{"velocity":4,"cell_size":{"value":2,"unit":"mm"},"cfl":1,"angular_speed":{"value":1800,"unit":"rpm"},"max_rotation":{"value":1,"unit":"deg"},"blades":6,"samples_per_passage":30}
```

The limits are 500 μs for convection, about 185.19 μs for blade passage and 92.59 μs for rotation. A 90 μs trial allows a 45 μs comparison over the same physical interval with the same load statistic, boundary conditions and inner acceptance checks. If the blade count is unknown, omit both blade keys when evaluating known constraints, and identify the blade-passage check as pending. A convenient trial value cannot certify temporal accuracy.

## Failed checks and missing data can coexist

Use [the partial history](../examples/analysis/partial-history.json) to reproduce the example. Split at each restart or scheme change before preparing the table. This synthetic input starts at iteration 91.

```sh
python scripts/analysis convergence examples/analysis/partial-history.json
```

Expected answer in Chinese:

> 现在不能放行。第 91 步已有质量失衡 0.3%，高于 0.2% 上限。第 93 步起还有未解释的警告。当前压降的两个完整窗口都合格，但要求三个窗口，还缺一个真实采样点。先检查出口正反向通量和源项符号，保留同一设置补采记录。补齐窗口本身不能解决守恒问题。

The first warning index is supplied by the example transcript metadata. With counts only, leave the time unknown. Distinguish a historical violation from a failure of the current final checks. A transient inner pass applies to one step only. See [analysis](analysis.md) and [diagnostics](error-recovery.md).

## Grid checks and scope

```sh
python scripts/analysis grid examples/analysis/grid-limits.json
```

With the supplied [synthetic grid data](../examples/analysis/grid-limits.json), changing from medium to fine moves the pressure drop by 1.493% of the fine value, within the project's 2% limit. The observed order is 2, extrapolated pressure drop 200 Pa, and fine GCI about 0.622%, above 0.5%. Report both facts. An additional systematic refinement should use the same extraction and convergence criteria. A numerical trend in this pressure drop alone gives no independent physical measurement.

For a two-level comparison or oscillatory sequence, state what is directly measurable and which estimates are unavailable. When a validation claim is requested, keep calibration data separate from independent measurements. Record matched conditions, uncertainty, acceptance limit and comparison result.
