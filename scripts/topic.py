"""Retrieve up to two notes, one linked decision and one check. No files are selected by user text."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
import unicodedata

SOURCE = Path(__file__).resolve().parents[1] / "references" / "answers.md"
LIMIT = 16384  # characters per question
# A distinctive signal outweighs a related word. Repetition never increases the score.
TERMS = {
    "transition": ("层流|转捩|过渡流|临界雷诺|转捩流|层湍|层流模型|laminar|transitional|transition|intermittency",
                   "re|reynolds|雷诺数|hydraulic diameter|水力直径|充分发展|流态|圆管|变径|fully developed"),
    "wall": ("y+|y plus|yplus|wall yplus|首层|第一层|边界层厚度|层高|近壁|膨胀层|边界层网格|棱柱层|滑移壁|自由滑移|零剪切|inflation|prism layer|first layer|first cell|near wall|free slip|wall shear|壁面剪切|壁面切应力|流动分离|separation",
             "壁面|粗糙|剪切|附面层|分离|摩阻|boundary layer|roughness|壁函数|wall function"),
    "turbulence": ("湍流|湍强|湍动能|耗散率|湍黏|湍粘|壁函数|壁面处理|粗糙|turbulence|turbulent|tke|sst|les|des|rans|rsm|k epsilon|k omega|k ε|k ω|wall function|wall treatment|roughness|menter|ewt",
                   "eddy|viscosity ratio|湍涡|强度|积分尺度|inlet intensity|kω|kε"),
    "pressure": ("操作压力|工作压力|参考压力|压力基准|表压|绝压|绝对压力|压力梯度|周期边界|周期性边界|周期通道|周期压降|总压|静压|operating pressure|gauge|absolute pressure|pressure gradient|streamwise periodic|pressure periodic|translational periodic|periodic flow|periodic boundary|periodic channel|periodic bc|static pressure|total pressure",
                 "背压|压降|压差|马赫|pressure drop|pressure loss|mach|compressible|可压缩|周期性|平移周期|periodic"),
    "boundary": ("回流|倒流|倒灌|反流|逆流|出口边界|压力出口|压力入口|边界条件|质量流量|流量入口|进出口|backflow|reverse flow|reversed flow|pressure outlet|pressure inlet|mass flow|boundary condition|back flow|outflow|inlet velocity|pressure far field|velocity inlet",
                 "入口|出口|进气口|出气口|流率|通量|法向|outlet|inlet|flux|开口|远场|far field|超声速|supersonic"),
    "motion": ("动网格|滑网格|滑移网格|重叠网格|刚体运动|旋转域|旋转区|负体积|运动网格|dynamic mesh|sliding mesh|overset|deforming|grid motion|cg motion|mrf|rotating frame|mesh motion|moving wall|six dof|6dof|moving mesh|负网格",
               "转速|旋转|变形|moving|rotation|rotating|remesh|rpm|叶轮|位移|扭矩|rotor|torque|mesh interface"),
    "species": ("组分|扩散系数|扩散率|物种|标量|质量分数|species|concentration field|diffusivity|diffusion coefficient|uds|mixture fraction|mass fraction|燃烧|反应速率|combustion|reaction",
                "混合物|扩散|混合度|浓度|浓度场|diffusion|concentration|transport|mixture"),
    "transient": ("时间步|时间间隔|时间推进|时间尺度|库朗|物理时间|步内|内迭代|步数|时间步长|flow time|time step|timestep|time increment|cfl|courant|time integration|time accuracy|time increments|iterations per|采样频率|时间分辨率",
                  "瞬态|步长|每步|频率|自适应|非稳态|时间平均|非定常|transient|unsteady|time dependent|time average|frequency|sampling"),
    "heat": ("传热|换热|流固耦合|共轭|热通量|热流|热源|热阻|热量|辐射|导热|能量方程|壁温|努塞尔|heat transfer|heat flux|conduction|conjugate|radiation|energy equation|thermal|nusselt|cht|heat source|wall shadow",
             "热|冷却|加热|温度|能量|温差|cooling|temperature|energy|heating|heat|shadow"),
    "phases": ("多相|气液|两相|相间|离散相|体积分数|相分率|自由液面|气泡|液滴|颗粒|粒子|空化|相变|蒸发|喷雾|表面张力|接触角|气蚀|vof|dpm|multiphase|two phase|volume fraction|free surface|particle|droplet|bubble|evaporation|particles|droplets|bubbles|cavitation|eulerian|surface tension|discrete phase",
               "相界面|气相|液相|固相|注入|液位|tracking|injection|vapor|phase|water level"),
    "numerics": ("残差|发散|不收敛|收敛性|网格无关|无关性|质量不平衡|质量守恒|网格质量|离散格式|松弛因子|浮点异常|数值不稳定|压力速度耦合|residual|convergence|diverge|relaxation factor|grid independence|mesh independence|divergence|converge|mesh refinement|grid convergence|gci|skewness|orthogonal quality|mesh quality|imbalance|floating point",
                 "监控量|振荡|质量差|守恒|收敛|迭代|加密|警告|稳态|converged|iteration|warning|refinement|conservation|oscillation|pseudo transient|simplec|piso"),
    "field": ("云图|等值线|后处理|流线|系数参考|参考值|力矩|升力|阻力系数|加权|面积平均|平均值|积分报告|报告定义|节点值|面值|contour|pathline|streamline|force coefficient|drag|lift|moment|reference values|contours|pathlines|streamlines|contours of|force coefficients|drag coefficient|area weighted|area average|mass weighted|post processing|report definition|surface integral",
              "提取|报告|导出|平均|积分|曲线|监测|plot|report|average|export|integral|profile|surface|系数"),
    "api": ("pyfluent|fluent session|grpc|slurm|hpc|python|journal|tui|py fluent|fluent scheme|自动化|脚本|续算|重启|保存|重读|卡住|挂起|读入|许可证|autosave|restart|checkpoint|launch fluent|cas.h5|dat.h5|solver.settings|attributeerror|license|stuck",
            "版本|接口|监视器|进程|服务器|加载|数据文件|日志|作业|cluster|monitor|session|version|case file|data file|solver|streaming"),
    "udf": ("udf|自定义函数|define|udm|udmi|编译|挂接|回调|并行|并行化|宏函数|compiler|hook|thread|parallel|segmentation fault|fluent.h",
            "内存|线程|源项|索引|宏|函数|跨分区|storage|index|hooking|source term|node"),
    "materials": ("多孔|渗透率|粘性阻力|黏性阻力|浮力|重力|理想气体|自然对流|物性|密度模型|变密度|porous|permeability|gravity|buoyancy|boussinesq|ideal gas|natural convection|variable density|non newtonian|非牛顿",
                  "材料|黏度|粘度|密度|viscosity|density|material|properties|静水|hydrostatic|无量纲|dimensionless"),
}


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"[\s_‐‑–—−-]+", " ", text)
    return re.sub(r"(?<![a-z])y\s*\+", "y+", text).strip()


def terms(pattern):
    # English token boundaries still work when a word touches Chinese text.
    return tuple(re.compile(r"(?<![a-z])" + re.escape(term) + r"(?![a-z])")
                 if term.isascii() or term.startswith("k") else re.compile(re.escape(term))
                 for term in pattern.split("|"))


RULES = {key: (terms(strong), terms(other)) for key, (strong, other) in TERMS.items()}


# Only promote a linked pair when the decision itself is identifiable.
# Expressions search a normalized string. A rule needs a match in every column.
# The first five sections address observed transport/feedback failures.
# A single mention of a solver option is insufficient to infer a fault.
ISSUE = ("发散|不收敛|震荡|振荡|突变|突增|突降|异常|报错|超限|失稳|不稳定|"
         "不对|过大|过高|过低|太大|太小|偏大|偏小|不变|不守恒|不平衡|不传热|"
         "没有变化|无变化|不一致|为零|没有热|排查|怎么查|漂移|飙升|骤升|不合理|不对劲|温度不同|不降|过热失稳|剧烈|不匹配|"
         "出错|卷气|吸气|吸入空气|吸进空气|nan|diverges|diverged|diverging|divergence|"
         "oscillations|oscillating|oscillates|unstable|instability|fails|failure|stuck|"
         "imbalance|mismatch|spikes|zero|not converging|too high|negative volume|air entrainment")
PHASE_CHANGE = ("相变|蒸发|汽化|冷凝|凝结|凝固|熔化|融化|沸腾|潜热|lee 模型|lee模型|"
                "evaporation|boiling|melting|solidification|condensation|latent heat|lee model")
MULTI = ("多相|两相|气水|水气|气液|液气|气相|液相|汽相|体积分数|分相|相分率|自由液面|"
         "自由表面|水面|液面|吸进空气|卷气|vof|eulerian|mixture model|multiphase|"
         "two phase|phase fraction|volume fraction|free surface|air entrainment")
DRIVE = ("泵|吸入|抽吸|抽水|吸口|吸气|吸进|卷气|进气涡|控制器|反馈|调节流量|闭环|"
         "动量源|恒流|pump|pumping|suction|feedback|pid|intake|control loop|momentum source")
BODY = ("涡激|振子|结构振动|刚体|六自由度|弹簧|动网格|网格运动|结构响应|运动方程|"
        "重叠网格|流固耦合|双向耦合|fsi|viv|cg motion|grid motion|overset|dynamic mesh|"
        "6dof|6 dof|six dof|rigid body|oscillating|fluid structure|two way coupling|弹性支撑|圆柱振动|耦合运动|振动位移|涡振|流致振动")
MECH = ("运动|速度|载荷|升力|位移|力矩|振动|涡激|结构|重叠网格|形变|刚体|阻尼|"
        "fsi|viv|motion|loads|force|forces|displacement|deformation|overset|6dof|six dof")
ENERGY = ("热|焓|温|冷|能量|导热|传热|相变|潜热|温度|thermal|temperature|cht|energy|"
          "heat|enthalpy|cooling|conduction|evaporation|condensation|boiling|melting|solidification")
THERMAL_PATH = ("共轭|热阻|壁与影|壁面耦合|耦合壁|流固|流体和固体|接触面|交界面|阴影壁|"
                "固体域|固体区|固固|wall shadow|coupled wall|coupled walls|conjugate|"
                "fluid solid|thermal contact|solid zone|solid region|cht|thermal interface")
APIS = "get surface data|get field data|pyfluent|python|py fluent|jupyter|solver.settings|tui|journal|脚本|solver.solution|transcript"
CLOCK = ("时间步|步长|步数|每步|流动时间|物理时间|每一步|瞬态|双时间|瞬时|时间推进|"
         "time step|timestep|time steps|timesteps|flow time|transient|dual time|time dependent")
FAULT_LINKS = (
    ("intake_control", ("phases", "udf"), MULTI, DRIVE, ISSUE + "|波动|夹气|夹带|回流|进气|吸入气|混入|卷进|抽入|吸空气|air intake|draws air|draw air|pulling air|entrains air|entrainment"),
    ("motion_loop", ("motion", "udf"), BODY, MECH, ISSUE + "|力突|飙升|负体积|飞掉|崩溃|blows up|blow up"),
    ("latent_feedback", ("phases", "heat"), PHASE_CHANGE, ENERGY + "|传质|lee|mass transfer", ISSUE + "|无蒸发|不凝结|不蒸发|不熔化|不会融化|没有蒸发|不发生|根本没有|偏低"),
    ("thermal_path", ("heat", "materials"), THERMAL_PATH, ENERGY, ISSUE + "|温差|热不|不导热|绝热|温度跳|adiabatic|temperature jump|no heat|no flux|cold wall"),
    ("source_loop", ("udf", "numerics"), "源项|热源|动量源|质量源|define source|volume source|source udf|source term",
     "udf|define|迭代|反馈|导数|线性化|非线性|变量|derivative|nonlinear|feedback|linearization", ISSUE),
)
FOCUS_LINKS = (
    ("phase_flux", ("phases", "field"), "干度|vapor quality|vapour quality|steam quality|mass quality|流动含汽率|截面含汽率|分相流量|phasic mass flow|phase mass flow",
     MULTI + "|沸腾|汽|蒸气|蒸汽|制冷剂|含气率|质量流量|质量分数|流量|流率|相含率|空隙率|滑移|截面|换热|饱和|两相流|boiling|slip|void fraction|flow quality|mixture|steam|vapor|vapour"),
    ("radiative_property", ("heat", "materials"), "发射率|吸收率|吸收系数|反射率|透射率|吸收比|发射系数|吸收参数|辐射参数|黑度|absorption coefficient|absorptance|absorptivity|emissivity|transmissivity|direct visible|direct ir",
     "壁|热|发射率|波段|辐射|阳光|太阳|红外|材料|玻璃|光谱|照射|不透明|emissivity|radiation|radiative|solar|wall|walls|spectrum|absorb|direct ir|direct visible|opaque|glass"),
    ("porous_law", ("materials", "pressure"), "多孔|填料|孔隙率|达西|渗透率|筛网|填充床|颗粒床|darcy|forchheimer|packed bed|porous|permeability|porosity|ergun",
     "阻力|压损|压差|压力|换算|系数|压降|拟合|速度|阻尼|达西|阻抗|pressure|coefficient|coefficients|resistance|pressure drop|velocity|ergun|darcy"),
    ("mesh_scale", ("numerics",), "网格|缩尺|划分|几何|坐标|实尺|mesh|meshing|grid|geometry|dimensions|coordinates",
     "放大|缩小|缩放|缩尺|长度单位|单位换算|尺寸不对|实际尺寸|原尺寸|实尺|几何比例|还原尺寸|几何尺寸|scale mesh|scaled|scale factor|geometry scale|scaling|rescale|length unit|length units|mesh scale|scale the mesh"),
    ("script_clock", ("api", "transient"), APIS,
     CLOCK + "|time statistics|flow time|run calculation|number of time steps|动画|animate|animation"),
    ("phase_energy", ("phases", "heat"), PHASE_CHANGE, "传热|焓|能量|温度|过冷|系数|过热|饱和|频率|传质|传相|热源|质量源|潜热|lee|temperature|energy|enthalpy|heat|mass transfer|coefficient|saturation|frequency|superheat|subcooling"),
    ("time_average", ("transient", "field"), "时间平均|瞬态|快照|统计时段|后半段|末段|时间窗|每步|多少步|每隔|time statistics|time average|transient|unsteady|sampling|time window",
     "时间平均|采样|统计|重置|均方根|脉动|时间均值|最后|mean over|time averaging|time averaged|time average|rms|time statistics|statistics"),
)
BASE_LINKS = (
    ("coupling_clock", ("udf", "transient"), "system coupling|系统耦合|耦合器|fsi|耦合步|耦合迭代|耦合轮|coupling iteration|coupling step|双向耦合", "迭代|iteration|步|step|回调|adjust|udf|交换|transfer|采样|coupling iteration"),
    ("periodic_phases", ("pressure", "phases"), "periodic boundary|periodic bc|平移周期|周期边界|周期通道|周期压|周期性边界|streamwise periodic|周期流|周期管|周期直管|周期段|periodic pipe|periodic duct|periodic domain|periodic boundaries|periodic conditions|periodic flow|translational periodic|periodic channel|周期面|periodic pair|周期性流动", "vof|多相|两相|气液|气水|体积分数|相分率|multiphase|two phase|eulerian|volume fraction"),
    ("job_validity", ("api", "numerics"), "pyfluent|python|journal|hpc|slurm|脚本|批量|批处理|batch|exit on error|自动化|返回码|transcript", "amg|求解失败|发散|算崩|迭代失败|数值错误|求解中止|求解中断|收敛失败|divergence|diverged|diverging|failed to converge|fatal error|solver error|solver failure|exit on error|exit code|浮点|批次|崩溃|停止判据|floating point"),
    ("report_api", ("api", "field"), "pyfluent|python|jupyter|solver.results|solver.solution|solver.settings|report definitions.compute|py fluent|tui", "通量|流率|流量|报告|积分|热流|控制台|report|reports|mass flow|heat transfer|flux|fluxes|integral"),
    ("sector_stations", ("motion", "boundary"), "扇区|单流道|叶道|风机|风扇|叶轮|轴流泵|sector|single passage|fan|impeller|blade passage|rotational periodic", "流量|流率|压升|压差|压力|静压|总压|测面|截面|取压|扭矩|轴功率|mass flow|flow rate|flowrate|pressure|torque|power|measurement plane|流速"),
    ("phase_pressure", ("phases", "pressure"), "空化|汽蚀|气蚀|沸腾|汽化|饱和压力|饱和蒸汽压|cavitation|vapor pressure|saturation pressure|boiling", "压|pressure|gauge|bar|absolute"),
    ("forces", ("field",), "升力|总阻力|阻力系数|升阻比|lift|drag|aerodynamic coefficient|aerodynamic coefficients|cl|cd", "参考|系数|翼|绕流|圆柱|管|投影|二维|展长|来流|实验|频率|平均|coefficient|coefficients|airfoil|wing|drag|lift|cylinder|reference|area|cl cd|cd cl"),
    ("hydrostatic", ("pressure", "materials"), "操作密度|工作密度|重力|浮力|竖直|垂直|静水|液柱|hydrostatic|operating density|gravity|buoyancy|vertical", "操作密度|工作密度|压力|压降|压差|压头|静压|表压|水头|水压|operating density|pressure|head loss"),
    ("advection_balance", ("numerics", "transition"), "迎风|一阶|二阶|upwind|first order|second order|离散阶|对流格式", "充分发展|周期|层流|平板|平行板|poiseuille|fully developed|laminar|periodic|parallel plates|没区别|没差|一样|相同|identical|same result"),
    ("high_order", ("numerics",), "迎风|一阶|二阶|upwind|first order|second order|高阶|higher order|离散格式", "收敛|残差|振荡|稳定|发散|精度|差异|residual|residuals|converge|convergence|divergence|diverges|unstable|instability|oscillations|accuracy"),
    ("rotor_clock", ("motion", "transient"), "转速|rpm|转角|滑网格|旋转|叶频|blade passing|rotor|sliding mesh|rotating", "步长|时间步|每步|每转|转一圈|叶频|角度步|time step|timestep|blade passing|flow time|steps per|per revolution"),
    ("interfacial_step", ("phases", "transient"), "vof|自由液面|自由表面|界面捕捉|液滴|气泡|毛细|表面张力|free surface|surface tension|interface tracking", "cfl|courant|subcycling|sub cycle|time step|timestep|time increment|时间步|步长|子步|库朗"),
    ("wall_heat", ("heat", "field"), "换热|壁温|热流|热通量|努塞尔|对流系数|传热系数|nusselt|heat transfer|heat flux|wall temperature|heat rate", "面积|报告|平均|提取|计算|怎么算|比较|参考|系数|表面|云图|不一致|努塞尔|nusselt|coefficient|report|average|surface|reference|integral"),
    ("scalar_hook", ("species", "udf"), "udf|define|源项|回调|挂接|source term|hook|hooking", "uds|组分|质量分数|物种|标量|浓度|扩散率|scalar|species|diffusivity|concentration"),
)
BASE_CHECKS = (
    ("check_datum", "操作压力|工作压力|背压|表压|绝压|绝对压力|绝对静压|压力基准|gauge|operating pressure|absolute pressure|bara|barg|bar|mpa|atm"),
    ("check_sector", "扇区|单流道|叶道|轴功率|扭矩|转矩|sector|impeller power|torque|shaft power|blade passage|rotational periodic"),
    ("check_gradient", "压降|压差|压梯|压力梯度|平移周期|周期压|pressure loss|pressure gradient|pressure drop|periodic channel|pressure difference"),
    ("check_turbulence", "湍强|湍流强度|湍动能|耗散率|强度和长度|tke|turbulence intensity|turbulent intensity|turbulent kinetic energy|dissipation rate"),
    ("check_observation", "pyfluent|py fluent|jupyter|python|接口返回|report definitions|监视器|采样|回调|script|transcript|udf|数据文件|data file"),
    ("check_thermal", "传热|换热|热流|热量|热源|热通量|热阻|导热系数|努塞尔|能量守恒|heat transfer|heat flux|heat rate|nusselt|energy balance|thermal conductivity"),
    ("check_accounting", "体积流量|流量|质量守恒|守恒|质量分数|秒|步数|kg/s|m3/s|m/s|mass flow|flow rate|mass balance|time steps|iteration count|百分比|占比|通量|积分报告"),
)
PERIODIC = terms("平移周期|周期边界|周期压|周期通道|周期管|periodic boundary|periodic boundaries|periodic pipe|periodic channel|periodic flow|periodic pressure|streamwise periodic")
EXTRA = SOURCE.with_name("cross-checks.md")
ENRICH = {
    "numerics": "一阶|二阶|迎风|空间离散|高阶|amg|upwind|first order|second order|higher order|网格收敛|数值扩散|数值耗散|发散了|迭代不稳|残值|红色警告|diverged|diverges|residuals",
    "pressure": "压力降|绝对静压|operating reference|操作密度|operating density|operating pressure|gauge pressure|竖管|水头|周期管|周期段|periodic pipe|periodic duct|periodic boundaries|压梯|背压|压损|压降|旋转周期|静水压|absolute static pressure|压升",
    "boundary": "质量流速|入口速度|入口流速|流量入口|速度入口|流量出口|出入口|喷口|压力远场|入流|出流|进气道|排气口|质量流率|mass flux|inflow|pressure farfield|opening",
    "motion": "力矩轴|涡轮|转矩|扭矩|轴功率|叶片|风机|动区域|搅拌器|单流道|扇区|叶道|turbine|shaft power|impeller|mixer|fan|oscillating",
    "field": "等值面|cl|cd|升阻|取值|取样|扭矩|力系数|压心|流线图|截面平均|iso surface|isosurface|report definitions|wall fluxes|surface integrals|reference area|参考面积|力报告",
    "materials": "操作密度|工作密度|operating density|热膨胀|水头|阻力系数矩阵|多孔跳跃|porous jump|hydrostatic pressure|黏度模型",
    "heat": "温度场|热平衡|传热系数|热对流|热功率|热流密度|热边界|绝热|heat rate|adiabatic|wall temperature|thermal resistance|enthalpy|导热率|焓值",
    "phases": "水和空气|空气和水|气水|相含率|界面面积|相界面|水面|相变|夹带|气相分率|液相分率|free surface|volume fractions|phase change|interfacial area|gas liquid|parcel",
    "transient": "耦合步|耦合迭代|频谱|coupling step|coupling iteration|subcycling|时间离散|采样间隔|time steps|time series|time histories|fft",
    "wall": "剪切应力|壁剪|首层厚度|脱体|贴壁|首层高度|第一层网格|近壁层|skin friction|boundary layer mesh",
    "turbulence": "turbulent intensity|耗散率|湍流度|湍流模型|湍粘比|湍能|turbulence intensity|reynolds stress|rng|les模型|湍流动能",
    "api": "jupyter|exit on error|transcript|批处理|重启动|断点|续跑|写文件|日志文件|求解器崩溃|automation|report definitions.compute|case data|batch mode|settings api",
    "udf": "自编函数|并行计算|源项宏|libudf|挂载|自定义标量|回调函数|execute at end|source udf",
    "species": "扩散通量|组份|组分输运|标量输运|反应物|摩尔分数|混合分数|species transport|mole fraction|mass transfer",
    "transition": "层流区|转捩模型|层流湍流|临界re|过渡模型|transition sst|intermittency model",
}

# Keep common aliases separate from specific two-way decisions.
ALIASES = {
    "heat": PHASE_CHANGE + "|热传导|环境温度|温度梯度|温升|温度分布|热导率|自然对流|natural convection|导热性|辐照|wall heat|heat source|heating power",
    "phases": MULTI + "|" + PHASE_CHANGE + "|油水|水油|水汽|汽液|汽泡|干度|液膜|液滴|雾化|沉积|颗粒相|离散颗粒|mixture model|atomization|film model|wall film|void fraction|particle tracking",
    "field": "总阻力|投影面积|阻力分解|压力阻力|压差阻力|报告值|扭矩法|云图|等值图|剖面图|剖面平均|升阻力|受力|摩擦力|受力面|分相流量|报告面积|截面面积|顶点|场数据|截面分布|轨迹线|壁面摩擦|采样数据|方向向量|time statistics|vertices|surface data|field data|vector field|mass average|time averaged|iso surface|surface area|data sampling|surface report|reports|weighted average",
    "api": "get surface data|get field data|恢复计算|读档|存盘|自动存|续跑|重启后|自动输出|流场文件|批作业|断点续传|卡死|挂起|动画|接口调用|离线读取|错误信息|缺少属性|读入解|加载解|命令行|命令流|restart file|transcript|error message|autosaving|animation|hdf5|.cas|.dat|cas.gz|dat.gz|ansys.fluent|file reader|settings api|batch job|read case|read data",
    "udf": "动量源|自定义源|源项线性化|函数宏|挂钩|子程序|宏定义|并行时|存储变量|反馈控制|控制器|闭环|调节器|控制律|pid|control loop|compiled udf|udfs|user defined|c code|profile udf|source function|face loop|cell loop|dynamic thread",
    "motion": BODY + "|网格变形|转动|网格旋转|旋转网格|滑动网格|旋转中心|转子|转轮|网格更新|旋转轴|形变|光顺|重构网格|remeshing|deformation|mesh rotation|rotating zone|rotating domain|rotate|rotated|mesh interface",
    "numerics": "网格划分|划网格|网格缩放|网格收敛|网格加密|负体积|负网格|拉伸|局部重构|偏度|正交质量|网格生成|体网格|边界层挤出|单元尺寸|单元大小|网格尺寸|尺寸函数|网格数量|网格无关|分辨率|尺度分析|数值振荡|监控残差|耦合算法|收敛不了|连续性方程|数值误差|步内收敛|网格畸变|单元数|网格尺度|sizing|converging|meshing|mesh generation|mesh size|cell size|cell count|aspect ratio|remeshing|negative volume|interpolation error|mass imbalance",
    "transient": "非定常|每个时间|每隔|每一步|每个物理步|每个步|跑多久|时域|时长|持续时间|统计时间|采样时间|步迭代|两秒|步距|时间统计|脉动|瞬态|随时间|timesteps|iterations per step|time dependent|time varying|transient controls|time data|physical time|time statistics|sample rate|intervals|averaging period",
    "boundary": "进气|来流速度|进口|压出口|入流量|质量通量|速度边界|流量分配|总流量|反向流|流向反了|回灌|流出边界|无滑移|进出流量|速度分布入口|排口|压力边界|inlet flow|static outlet|inlets|outlets|no slip|velocity profile|boundary profile|flow split",
    "wall": "壁面切|剪切力|壁面摩擦|压差阻力|摩擦阻力|阻力分解|壁函数|边界层分离|壁面分辨率|壁厚网格|边界层厚|摩擦系数|雷诺壁面|wall stress|skin friction|wall function|wall functions|wall adjacent|boundary layer resolution",
    "turbulence": "湍流强度|湍粘|湍黏|涡粘|湍流长度|湍流尺度|湍动粘度|强度比|湍能|湍流粘性比|eddy viscosity|kε|kω|k omega sst|large eddy|turbulent viscosity|reynolds stresses|intensity and length",
    "pressure": "操作压|工作压|绝对压|大气压|相对压力|声速|激波|壅塞|阻塞流|水压|标准大气压|真空度|海拔|总静压|表压力|pressure reference|operating conditions|shock wave|choked|choking|reference pressure|vacuum pressure|stagnation pressure|ambient pressure",
    "materials": "填料床|颗粒床|惯性阻力|达西|阻力参数|孔隙率|填充层|流变|比热|多项式|状态方程|物性参数|实际气体|非牛顿|黏性系数|粘性系数|物性表|导热系数|定压比热|热容|混合密度|黏度随|粘度随|porosity|viscous resistance|darcy|ergun|packed bed|specific heat|property table|real gas|material properties|equation of state",
    "species": "质量扩散|分子扩散|体积浓度|反应物|化学反应|气体组分|示踪|湿空气|水蒸气浓度|组分扩散|污染物|氧浓度|humidity|tracer|pollutant|chemistry|reaction rate|passive scalar|transport equation",
    "transition": "入口段|发展段|水力发展|充分发展|进口段|雷诺数|入口长度|发展长度|流态判别|entrance length|developing flow|fully developed|flow regime|reynolds number",
}
PAIR_HINTS = (
    (("udf", "turbulence"), "udf|自定义函数|profile udf|define profile", "湍强|湍流强度|k 和 ε|k 和 epsilon|湍动能|湍流入口|湍流边界|turbulence intensity|turbulent intensity|turbulent kinetic energy"),
    (("phases", "field"), MULTI, "patch|初始化|初始液位|initialization|initialize", "体积|报告|加权|volumes|mass weighted|volume fraction|report|volume integral"),
    (("motion", "field"), "扭矩|转矩|力矩|轴功率|shaft power|torque", "提取|报告|换算|功率|读出|扭矩法|report|power|calculate|extract"),
    (("api", "field"), APIS, "顶点|场数据|坐标|面数据|流场数据|导出结果|vertices|field data|surface data|surface ids|contour|postprocessing"),
    (("motion", "numerics"), "光顺|变形|重构|负体积|重剖分|remeshing|smoothing|dynamic mesh|moving mesh", "偏度|拉伸|网格|质量|重构|负体积|skewness|quality|negative|remeshing|stretching"),
    (("transition", "wall"), "充分发展|发展段|入口段|发展长度|entrance length|fully developed|developing flow", "截面|入口段|剖面|压降|摩擦|沿程|壁面|入口长度|wall shear|profile|profiles|entrance length"),
    (("boundary", "transient"), "入口|inlet|inlets", "每步|时变|每个时间|随时间|按时间|周期变化|time dependent|time varying|each step", "分配|比例|出口|分流|outlets|split|branch"),
    (("field", "boundary"), "二维|2d|轴对称|平面模型|axisymmetric|two dimensional", "流量|面积|流率|深度|进口|入口|出口|inlet|flux|outlet|area|mass flow", "面积|深度|报告|报 |m2|m^2|area|depth|report"),
    (("motion",), "转动|旋转|rotate|rotation", "网格区|网格域|外流|迎角|网格区域|cell zone|攻角|angle of attack|mesh zone"),
    (("phases", "turbulence"), MULTI, "湍强|湍流强度|湍流尺度|湍流模型|turbulence model|turbulence intensity|turbulent intensity"),
)
CHECK_CONTEXT = (
    ("check_scale", "比例|尺寸|倍率|倍数|倍|单位|缩放|缩小|放大|%|scale|scaling|rescale|units"),
    ("check_progress", CLOCK + "|总时长|步数|time limit|flow time"),
    ("check_phase_rate", "流量|流率|质量通量|质量流量|分相流量|流速|kg/s|l/min|ml/min|mass flow|flow rate|flowrate|mass flux"),
)
LINKS = FAULT_LINKS + FOCUS_LINKS + BASE_LINKS
CHECKS = BASE_CHECKS + CHECK_CONTEXT
EXTRA_RULES = {k: terms(ENRICH[k] + "|" + ALIASES[k]) for k in ENRICH}
LINK_RULES = [(name, pair, [terms(x) for x in columns]) for name, pair, *columns in LINKS]
PAIR_RULES = [(pair, [terms(x) for x in columns]) for pair, *columns in PAIR_HINTS]
CHECK_RULES = {name: terms(expr) for name, expr in CHECKS}


def _any(group, text):
    return any(term.search(text) for term in group)


def _valid(question):
    if not isinstance(question, str) or len(question) > LIMIT or not question.strip() or "\x00" in question:
        raise ValueError(f"Use a nonblank question of up to {LIMIT} characters.")
    return normalize(question)


# Check selection looks for evidence, not any isolated numeral or unit fragment.
AMOUNT = re.compile(
    r"(?<![a-z0-9.])(?:\d+(?:\.\d+)?|\.\d+)(?:e[+ ]?\d+)?\s*"
    r"(?:%|°[cf]?|℃|kpa|mpa|pa|bar[ag]?|atm|psi|torr|mmhg|"
    r"(?:kg|g|l|ml|m3|m\^3|m|km|w|kw)\s*/\s*(?:s|min|h|hr|m[23]?|m\^[23])|"
    r"min|ms|us|μs|sec|seconds?|hours?|s|h|秒|步|转|倍|分钟|小时|毫秒|"
    r"rpm|hz|kg|mm|cm|km|μm|um|m[23]?|m\^[23]|kw|mw|w|k|j|kj|n|牛|米|帕|瓦)(?![a-z])")
P_VALUE = re.compile(r"\d\s*(?:kpa|mpa|pa|bar[ag]?|atm|torr|mmhg|psi)(?![a-z])")
CALC = terms("计算|怎么算|求解公式|换算|单位|取值|设为|填多少|换成|算成|算出|如何求|多少|量纲|"
             "对比|误差|差了|反推|核对|对不|不一致|能否用|给多大|多长|乘以|除以|"
             "calculate|compute|convert|conversion|estimate|units|formula|how much|how many|value|dimension|validate")
READBACK = terms("重启|续算|重读|保存|监控|取值|返回|报告|获取|读出|读数|读取|写出|回调|"
                 "日志|验证|读入|加载|报错|报错信息|失败|没生效|生效|取不到|不存在|导出|输出|"
                 "提取|卡住|崩溃|监测|属性|接口|字段|读取|时序|失效|错误|数组|坐标|空值|异常|"
                 "settings|monitor|monitors|return|returns|read|result|results|log|report|reports|save|sample|"
                 "restart|transcript|error|extract|failed|failure|attributeerror|callback|data file|write|readback|none")
MOTION_MACRO = re.compile(r"(?<![a-z])define (?:cg motion|grid motion|geom|sdof properties)(?![a-z])")
SCALAR_MACRO = re.compile(r"(?<![a-z])define diffusivity(?![a-z])")
CODE = terms("udf|define|宏|自定义函数|libudf|cg motion|grid motion|custom code|user defined")
OBS_LINKS = {"job_validity", "report_api", "coupling_clock"}
NO_NUMERIC = ({row[0] for row in FAULT_LINKS} |
              {"radiative_property", "phase_flux", "forces", "time_average", "advection_balance", "high_order"})
REPORT_TIME = terms("写入|获取|读出|提取|监控|后处理|report|extract|surface data")
BAR_PLOT = re.compile(r"(?<![a-z])bar (?:chart|graph|plot)(?![a-z])")
BODY_SIGNAL = terms("运动|振动|载荷|位移|受力|涡激|振荡|振幅|fsi|力矩|结构响应|oscillating|lift|force|forces|loads|oscillations|vibration|fluid structure|6dof|6 dof|six dof|deformation|displacement|deforming")
TIME_META = terms("time average|time statistics|统计|时间平均|平均值|时间均值|统计量|平均温度")
STEP_FAILURE = terms("dt|时间步|步长|步数|剩余|每步|每个时间步|步末|时间推进|时间限制|停了|停止|步只|"
                     "达到|只到|实际时间|流动时间|多久|time step|flow time|time steps|iteration limit|stopped|stop|time limit")
FLOW_DATA = re.compile(r"\d\s*(?:kg|g|l|ml|m\^?3|升|毫升)\s*/\s*(?:s|min|h|hr|秒|分|分钟)(?![a-z])")
MEASURE = terms("测量|实测|压差|压降|算式|单位|功率|压力梯度|梯度|换算|偏差|热阻|每米|每秒|实尺|压损|"
                "公式|参考值|流量|流率|面积|比例|时间步|measurement|drop|loss|verify|gradient|flux|power|flow rate")
SEC = terms("扇区|单流道|叶道|轴功率|扭矩|转矩|sector|impeller power|torque|shaft power|blade passage|rotational periodic")
TURB_VALUE = terms("湍强|湍流强度|耗散率|动能|长度尺度|intensity|dissipation rate|tke")
P_LABEL = terms("操作压力|操作压|工作压力|压力基准|表压|绝压|绝对压|操作条件|真空度|gauge|gauge pressure|operating pressure|absolute pressure|bara|barg")
PRESSURE_DELTA = terms("压梯|压力梯度|压降|压损|压差|pressure drop|pressure loss|pressure gradient|pressure difference")
UNIT_VALUE = re.compile(r"(?:^|[^a-z])(?:kg/s|m\^?3/s|pa/m|w/m2|w/m3|w/m\^[23]|m/s|l/min|ml/min|1/m)(?![a-z])")



def _match(groups, text):
    return all(_any(group, text) for group in groups)


def _select_base(text):
    scores = {}
    for key, (strong, other) in RULES.items():
        hits = sum(bool(term.search(text)) for term in strong)
        soft = sum(bool(term.search(text)) for term in other)
        novel = _any(EXTRA_RULES[key], text)
        if hits or novel or soft >= 2:
            scores[key] = 5 * hits + 5 * novel + min(soft, 4)
    if P_VALUE.search(text) and not scores:
        scores["pressure"] = 5
    ranked = sorted(scores, key=scores.get, reverse=True)
    macro = MOTION_MACRO.search(text)
    if SCALAR_MACRO.search(text):
        return ["species", "udf"], "scalar_hook"
    for name, pair, groups in LINK_RULES:
        if macro and name != "motion_loop":
            continue
        if not _match(groups, text):
            continue
        if name == "script_clock" and not _any(STEP_FAILURE, text):
            if _any(TIME_META, text) or _any(REPORT_TIME, text):
                continue
        if name == "motion_loop" and not (macro or _any(BODY_SIGNAL, text)):
            continue
        if name == "high_order" and "motion" in scores:
            pair = ("numerics", "motion")
        if name == "motion_loop" and not (_any(CODE, text) or macro):
            pair = ("motion", "numerics")
        if name == "intake_control" and "udf" not in scores and "反馈" not in text:
            pair = ("phases", "boundary")
        if name == "source_loop":
            for field in ("species", "phases", "heat"):
                if field in scores:
                    pair = ("udf", field)
                    break
        if name == "forces" and "materials" in scores and "多孔" in text and "绕流" not in text:
            continue
        if name == "forces" and any(k in text for k in ("圆柱", "升力振幅", "频谱", "shedding", "cylinder")):
            pair = ("field", "transient")
        if name == "forces" and ("阻力分解" in text or "摩擦" in text):
            pair = ("field", "wall")
        if name == "porous_law" and "跳跃" in text and "压力" not in text:
            pair = ("materials", "boundary")
        return list(dict.fromkeys([*pair, *ranked]))[:2], name
    if macro:
        return ["motion", "udf"], None
    for pair, groups in PAIR_RULES:
        if _match(groups, text):
            return list(dict.fromkeys([*pair, *ranked]))[:2], None
    return ranked[:2], None


def _check(text, topics, link):
    if not topics:
        return None

    def cue(k):
        return _any(CHECK_RULES[k], text)

    known = bool(AMOUNT.search(text))
    calc = _any(CALC, text)
    units = bool(UNIT_VALUE.search(text))
    if link in OBS_LINKS:
        return "check_observation"
    if "field" in topics and "boundary" in topics and ("面积" in text or "area" in text) and known:
        return "check_accounting"
    if link == "mesh_scale":
        return "check_scale" if cue("check_scale") and (known or calc or "%" in text) else None
    if link == "script_clock":
        if known and _any(STEP_FAILURE, text):
            return "check_progress"
        return "check_observation" if _any(READBACK, text) else None
    if link == "intake_control":
        return "check_phase_rate" if cue("check_phase_rate") and (FLOW_DATA.search(text) or calc) else None
    if link in NO_NUMERIC:
        return None
    if link == "sector_stations" or ("motion" in topics and _any(SEC, text)):
        return "check_sector" if known or calc or cue("check_accounting") or "功率" in text else None
    if link == "porous_law":
        return "check_gradient" if (known or units) and _any(PRESSURE_DELTA, text) else None
    if link == "periodic_phases":
        return "check_accounting" if known or units or calc or "流量" in text else None
    if "pressure" in topics:
        if link == "hydrostatic":
            return None
        if link == "phase_pressure":
            return "check_datum"
        if _any(PERIODIC, text) or (_any(PRESSURE_DELTA, text) and (calc or known or units)):
            return "check_gradient"
    if ("pressure" in topics or "boundary" in topics or "materials" in topics) and link != "phase_energy":
        if P_VALUE.search(text) or (_any(P_LABEL, text) and (calc or known or "基准" in text)):
            return "check_datum"
    if "turbulence" in topics and _any(TURB_VALUE, text) and (calc or known or units or "估" in text):
        return "check_turbulence"
    if "transient" in topics and _any(STEP_FAILURE, text) and known and ("api" in topics or "日志" in text):
        return "check_progress"
    if ("api" in topics or "udf" in topics) and _any(READBACK, text):
        return "check_observation"
    if "heat" in topics and cue("check_thermal") and (known or calc or units or ("导热率" in text and "热流密度" in text)):
        return "check_thermal"
    if "phases" in topics and cue("check_phase_rate") and FLOW_DATA.search(text):
        return "check_phase_rate"
    reports_flow = "boundary" in topics or "field" in topics
    if cue("check_accounting") and (
        (units and (reports_flow or calc)) or (known and _any(MEASURE, text)) or (calc and reports_flow)
    ):
        return "check_accounting"
    return None


def plan(question):
    """Return stable identifiers. Never copy the source question into an excerpt."""
    text = BAR_PLOT.sub("chart", _valid(question))
    topics, link = _select_base(text)
    return {"topics": topics, "link": link, "check": _check(text, topics, link)}


def select(question: str) -> list[str]:
    return plan(question)["topics"]


def _sections(path, keys):
    sections = {}
    for chunk in path.read_text(encoding="utf-8").split("\n## ")[1:]:
        key = chunk.split(" ", 1)[0]
        if key in sections:
            raise ValueError("Duplicate section")
        sections[key] = "## " + chunk.strip()
    if set(sections) != set(keys):
        raise ValueError("Missing or unregistered section")
    return sections


def read_sections():
    return _sections(SOURCE, RULES)


def read_extras():
    return _sections(EXTRA, [row[0] for row in LINKS + CHECKS])


def retrieve(question):
    route = plan(question)
    base = read_sections() if route["topics"] else {}
    extra = read_extras() if route["link"] or route["check"] else {}
    parts = [base[k] for k in route["topics"]]
    parts += [extra[k] for k in (route["link"], route["check"]) if k]
    return {"topics": route["topics"], "text": "\n\n".join(parts)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--json", action="store_true", help="include topic IDs")
    cli.add_argument("--list", action="store_true", help="print only available headings")
    cli.add_argument("--trace", action="store_true", help="return only selected topic, link and check keys")
    args = cli.parse_args()
    try:
        if args.list:
            output = "\n".join(x.splitlines()[0] for x in read_sections().values())
        else:
            raw = sys.stdin.buffer.read(LIMIT * 4 + 5)
            if len(raw) > LIMIT * 4 + 4:
                raise ValueError("Question is too long")
            question = raw.decode("utf-8-sig").strip()
            if args.trace:
                print(json.dumps(plan(question), ensure_ascii=True))
                return 0
            data = retrieve(question)
            output = json.dumps(data, ensure_ascii=False) if args.json else data["text"]
    except (OSError, ValueError) as exc:
        print(f"Topic lookup failed: {exc}", file=sys.stderr)
        return 2
    if output:
        sys.stdout.buffer.write((output + "\n").encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
