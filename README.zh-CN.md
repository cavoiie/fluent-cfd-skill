# Fluent CFD Skill

[English](README.md) · 简体中文 · [中文提问示例](PROMPTS.zh-CN.md) · [MIT 许可证](LICENSE)

在 Codex 里用自然语言计算 Fluent 输入参数、检查算例、判断收敛或安排多工况任务。也可以直接运行 Python 命令。9 个计算器、2 个分析器和多工况扫描的内置示例都能离线运行，无需 Fluent 许可证。

## 按题选读

v3.5.1 保留 15 段[基础专题](references/answers.md)。在技能根目录运行 `python scripts/topic.py`，通过标准输入提供 UTF-8 问题。每题最多读两个基础段、一个[联合判断和一个核验方法](references/cross-checks.md)。26 条联合判断包含 5 种故障排查。10 个核验段用于具体量值、单位、设置与独立读数。版本号或无关数字本身不会触发时间核算。

用 `--list` 列出基础目录，`--trace` 查看选择的主题、关联判断和核验编号，`--json` 获取主题与正文。脚本离线按中英文词组和组合条件排序，无需项目文件，不执行问题中的文字。宿主须主动调用。若结果为空或意图不符，按标题选读。多目标分开提问，核对实际过程、物理假设和报告定义。

可从技能根目录试运行以下 Python 片段。

```python
import subprocess, sys
q = "跌落过程中的动网格如何检查？"
r = subprocess.run([sys.executable, "scripts/topic.py", "--json"],
                   input=q.encode("utf-8"), capture_output=True, check=True)
print(r.stdout.decode("utf-8"))
```

## 从一个问题开始

可以只问“这段结果能交吗？”并附现有记录、工况和判据。入口按问题选择核查步骤。日志缺了一个窗口，仍能报告已有的守恒超限。网格加密只通过了一个门槛，也会分开说明。[查看简问和示例](references/short-requests.md)

> 用 $fluent-cfd 估算光滑圆管首层高度。水的密度 1000 kg/m³，动力黏度 1 cP，管径 25 mm，平均流速 2 m/s，充分发展湍流，目标 y+ 为 1。分别给出壁面到第一层单元中心的距离和整层高度。

[相同输入的示例](examples/calculators/y-plus.json)给出 Re 约 50,000。单元中心距壁面约 9.72 μm，若棱柱正交且中心位于半高处，首层总高约 19.44 μm。实际建模时需按所选近壁处理确定目标，并用求解后的壁面数据复核。

| 工具 | 能回答的问题 |
|---|---|
| [y+](references/calculators.md#y-plus) | 给定剪切应力或适用的经验式，首层该多高？已求解壁面有多大比例超标？ |
| [湍流入口](references/calculators.md#turbulence) | 如何由来流、强度和尺度换算 k、ε、ω？ |
| [时间步长](references/calculators.md#time-step) | 对流、声速、旋转、叶片通过、频率和界面运动中，哪个限制最严格？ |
| [物理时长](references/calculators.md#flow-time) | 跑完推进了几秒？内迭代上限是多少？从续算点到目标还需几步？ |
| [出口回流](references/calculators.md#reverse-flux) | 正向、反向和净质量流量各是多少？回流面积和回流质量占比有何区别？ |
| [压力换算](references/calculators.md#pressure) | 操作压力变化后表压怎么填？如何从压降求梯度并回算单周期压降？ |
| [扇区换算](references/calculators.md#sector) | 整机与等分扇区的积分流量如何互算？ |
| [无量纲数](references/calculators.md#dimensionless) | 给定物性和特征尺度能算出哪些无量纲数？ |
| [边界层网格](references/calculators.md#inflation) | 首层高度、层数、增长率、总厚度四项中，已知三项如何求第四项？ |
| [收敛与守恒](references/analysis.md#iterative-convergence) | 残差、目标量波动和漂移、收支、场量范围及警告是否同时达标？ |
| [网格无关性](references/analysis.md#spatial-refinement) | 两套网格相差多少？三套网格能否估计表观阶数、外推值和 GCI？ |
| [多工况扫描](references/studies.md) | 如何展开组合、隔离输出、跳过已完成工况、检查中断并汇总 CSV？ |

## 安装与运行

1. 解压发布包。若使用 GitHub 的 **Download ZIP**，把解压后的目录改名为 `fluent-cfd`。打开这个目录应直接看到 [SKILL.md](SKILL.md)、`scripts/` 和 `references/`，避免多套一层目录。
2. 升级前把旧版备份到技能搜索目录之外。参照 [Codex 技能目录说明](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)选择一个位置。个人使用放到 `~/.agents/skills/fluent-cfd/`，单个项目使用放到 `<仓库根目录>/.agents/skills/fluent-cfd/`。若现有版本已在 `$CODEX_HOME/skills/fluent-cfd/`（常见为 `~/.codex/skills/fluent-cfd/`），可直接更新原位置，避免同时保留两份。
3. 新开对话，输入 `$fluent-cfd` 指定使用。Codex CLI 可用 `/skills` 核对，如未发现可重启客户端。

使用 Python 3.10+，从本目录运行以下示例。计算器和分析器支持 UTF-8 JSON 文件或标准输入 `-`。数值默认使用 SI，其他单位见[说明](references/calculators.md#units)。实际任务请把配置复制到项目目录，换成自己的数据和验收阈值。

```sh
python scripts/calculators y-plus examples/calculators/y-plus.json
python scripts/calculators turbulence examples/calculators/turbulence.json
python scripts/calculators time-step examples/calculators/time-step.json
python scripts/calculators flow-time examples/calculators/flow-time.json
python scripts/calculators reverse-flux examples/calculators/reverse-flux.json
python scripts/calculators pressure examples/calculators/pressure.json
python scripts/calculators sector examples/calculators/sector.json
python scripts/calculators dimensionless examples/calculators/dimensionless.json
python scripts/calculators inflation examples/calculators/inflation.json
python scripts/analysis convergence examples/analysis/convergence.json
python scripts/analysis grid examples/analysis/grid.json
python scripts/study.py plan examples/study/velocity.json
python scripts/study.py run examples/study/velocity.json --out ../runs/velocity
```

时间步示例中转角限制最严，初值约 92.59 μs。网格示例的细网格 GCI 约 0.1031%。多工况示例组合三种速度与两种管径，结果写入 `../runs/velocity/summary.csv`。再次执行同一命令可跳过完整且未变的结果。`DONE` 表示工具执行完成，验收要看 `outcome` 和指标。仿真工况需提供经审查的外部 Python 驱动。

## 复核缺证据与已失败并存的情况

```sh
python scripts/analysis convergence examples/analysis/partial-history.json
python scripts/analysis grid examples/analysis/grid-limits.json
```

第一条会同时给出 `failed_criteria` 和 `unevaluated_criteria`。本例压降少一条记录，已知质量和警告仍然失败。第二条分别判断细中变化和细网格 GCI。`within_limit` 只代表 GCI，全部已声明阈值见 `declared_checks`。输入输出和 Python 兼容性详见[说明](references/analysis.md)。已知正交棱柱单元中心位置时，首层估算可给出 `center_fraction`，例如中心位于全高 45% 处填 0.45。

## 离线读取算例

额外需要 h5py 和 NumPy。将 `../project` 换成实际项目路径，确保算例与数据对应，导出到新文件。可对照[官方弯管样例的校验值](examples/offline/elbow1.json)，示例大文件需从该文件注明的来源另取。

```sh
python scripts/inspect_case.py ../project/elbow1.cas.h5 --data ../project/elbow1.dat.h5 --zone wall --export-y-plus ../project/wall.json --json
python scripts/calculators y-plus ../project/wall.json
```

[离线读取器](references/offline-inspection.md)核对面区类型和实际字段覆盖，缺失的 y+ 不会被当成零。几何数据足够时按面积加权，降级到按面数统计时会标明依据。单帧不能证明收敛。收敛分析读规范化后的表格，瞬态内迭代分析只适用于一个物理步。

## 求解前检查和测试

```sh
python scripts/audit_environment.py --json
python scripts/mcp_catalog.py examples/mcp/catalog.json
python scripts/validate_case_contract.py assets/case-contract.template.json --draft --json
python scripts/validate_case_contract.py assets/transient-contract.template.json --draft --json
python -B -m unittest discover -s tests
```

以上命令不会启动 Fluent。测试需要源码或完整压缩包，缺少 HDF5 依赖时相应测试会跳过。要复测官方弯管样例，请先将环境变量 `FLUENT_ELBOW_EXAMPLE` 指向该样例的文件夹。环境检查分别探测解释器和导入能力。MCP 示例只检查工具清单。正式求解需核对版本、许可证、算例状态和真实接口。

- [算例配置](references/case-contract.md)有稳态、瞬态两份模板。填写真实项目配置后去掉 `--draft` 进行正式检查。
- [会话保护](references/session-tools.md)在替换已有算例前先备份并核查。仅在兼容的新会话中按需启用自动回滚。
- [受控求解](references/controlled-solve.md)接收已准备好的 PyFluent 求解器与现场监控回调。时间上限约束下一批命令的派发，无法强制中断阻塞中的调用。
- [接口说明](references/pyfluent-mcp.md)和[验收依据](references/validation-checklist.md)说明如何核对权限、检查点、数值验证及独立测量数据。
