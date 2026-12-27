# 保护已有会话与选择自动回滚

`scripts/session_tools.py` 只提供 Python 函数。调用方负责连接、识别会话和确认文件系统。模块不会启动求解器、关闭已有会话、申请许可证，也不会自动重试失败的操作。

## 在已有会话中替换算例

只读审查当前算例时直接查询会话。需要换算例时，先确认用户已授权替换当前内容。查清当前算例标识、是否含解数据及运行状态，排除其他写入者。若状态不明、会话繁忙或有未保存的独立资源，保留现场。需要时改用独立会话。

适用于 PyFluent 和 Fluent 使用同一绝对路径、能读写同一文件的本地共享目录。服务器、容器或 HPC 的路径和文件传输需独立核对。逐个确认适配器支持 `settings.file` 下的读写命令和 `settings.solution.run_calculation.iterating()`。连接已有会话时保留其版本、精度、维度、核数与所有权。

从技能根目录导入模块。下例中的授权、当前算例状态和回读函数由调用方按现场证据提供。

```python
from scripts.session_tools import replace_attached_case, SessionReplacementError

try:
    loaded = replace_attached_case(
        solver, requested_case_path, checkpoint_directory,
        authorized=user_authorized_replacement,
        current_state=verified_resident_state,
        with_data=load_matching_data,
        readback=verify_loaded_case,
        verify_checkpoint=verify_saved_files,
    )
except SessionReplacementError as exc:
    print(exc.stage, exc.checkpoint, exc.state_uncertain)
    raise
```

| 参数 | 要求 |
|---|---|
| `authorized` | 只有已确认本次替换在用户授权范围内时才传入 `True`。只读请求不能用于替换。 |
| `current_state` | 明确当前会话为空时传入 `"empty"`。只有设置和网格时使用 `"case"`。已有初始化场或求解数据时使用 `"case_data"`，即使文件名未保存。 |
| `with_data` | 单独说明新输入是否带解数据。传入 `True` 时检查同名的 `.cas.h5` 与 `.dat.h5`，或 `.cas` 与 `.dat`。应事先核实文件对应关系和依赖项。 |
| `readback` | 必需回调 `readback(solver, resolved_case_path, with_data)`。从实际会话读取算例身份、区域及必要的解数据、时间或迭代状态，与预期逐项比对。只有确认通过才返回 `True`。 |
| `verify_checkpoint` | 可选回调 `verify_checkpoint(files)`。字典含 `case` 路径，保存解数据时另含 `data` 路径，均为 `Path`。可验证 HDF5 结构、网格和场覆盖、当前算例标识及摘要，验证通过才返回 `True`。 |

工具先检查新输入路径和必要文件，再用新建的随机子目录备份现有非空会话。它要求写入命令未返回失败，且每个预期文件都存在、非空、具有 HDF5 签名。签名检查只辨认文件格式，重要算例应使用结构校验回调并保留外部 UDF、profile 等依赖。备份通过后才调用 `read_case` 或 `read_case_data`，并立即执行回读。若当前会话为空则跳过备份。

成功时记录返回字典中的 `checkpoint`。输入和权限错误会在执行前抛出异常。备份、读取或回读失败时，`SessionReplacementError.stage` 分别为 `checkpoint`、`read` 或 `readback`。异常中的路径可能指向未写完整的文件。保留异常原因、备份和现场，先确认命令是否仍在执行，再决定恢复方式。不要直接重复读取、覆盖或关闭原会话。

## 按能力选择 resilient mode

[PyFluent 0.45.0 版本记录](https://fluent.docs.pyansys.com/version/stable/changelog.html)和[自动检查点说明](https://fluent.docs.pyansys.com/version/stable/user_guide/resilient_mode.html)给出了支持范围。用实际启动函数和已安装发行版版本构造选项。下例仅检查参数。

```python
from importlib.metadata import version
from scripts.session_tools import resilient_launch_options

options = resilient_launch_options(
    pyfluent.launch_fluent,
    pyfluent_version=version("ansys-fluent-core"),
    origin="pyfluent_launch", mode="solver", transport="grpc",
    requested=enable_resilience,
)
```

默认返回空字典。只有显式请求、PyFluent 稳定版至少为 0.45.0、启动函数明确接受 `resilient_mode` 关键字且由 PyFluent 新启动 gRPC 求解会话时，才返回 `{"resilient_mode": True}`。已附着会话、REST、网格模式、旧版或接口签名不明时，启用请求会报错。保留普通检查点流程。此函数不自动创建备用实例，也不判断 Fluent 产品与客户端是否兼容。

## 核对是否真的回滚

在受支持的求解操作前保存 `before = capture_outcome(solver)`，遇到命令失败后调用 `rollback_status(solver, before)`。它只认可新出现的 `solver.resilient.last_outcome.rolled_back` 布尔值。返回 `True` 表明接口报告已回滚，仍须回读关键状态。返回 `False` 表明本次结果没有确认回滚成功，返回 `None` 表明无新证据。需要串行控制并核实异常对应本次操作。超时后先核对进程和求解器状态。
