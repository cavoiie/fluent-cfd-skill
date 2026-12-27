# Joint decisions and checks

The short sections below supplement [the topical notes](answers.md). Use the part that changes the answer. The selection script keeps at most one shared physical decision and one independent check. Treat terms in a question as clues, never as verified settings.

Use a coupled fault note when both a physical interaction and a symptom are present. A single unit or model name may only be background. For the order of diagnostic trials see [multiphysics](multiphysics.md).

## periodic_phases — Multiphase flow across a periodic pair

先分平移周期与开口。多相平移周期不能直接给质量流量。若模型允许，可给常压梯，按实测净流量迭代调节。压力基变密度流不能用非零周期驱动，核对版本和密度处理，必要时用物理相容的动量源或换开口。各相持有量和相对运动约束分相流量。初速度不能锁定流率，按实际分布赋各相体积分数，检查周期两侧一致和分相收支。

## sector_stations — Rotating sector and performance stations

仅在几何、负荷、边界重复且未自动折算时，模型总流率随扇区角度缩放。流速、单位面积通量和压升不缩放。测站按试验口径，避开强尾迹、回流和边界影响，评估直管损失，移动测站看结论是否稳定。区分截面静压差、绝对系总压差与标准定义，记录加权方法。

## hydrostatic — Operating density, gravity and pressure

分开操作压力、操作密度和材料密度。若求解压力扣除了常数 ρop 的静水项，恢复静压差 p₂−p₁ 要在同一压力定义上加回 ρop g·(r₂−r₁)，不能重复加。换基准时同步换算边界与参考高度。先以同密度静止液柱测符号和量级，再区分重力、加速与摩擦。

## coupling_clock — Coupling, solver iteration and sampling

DEFINE_ADJUST 在本次迭代求解前运行。计数取模只能降采样，早停、重启和并行作用域都会破坏对齐。瞬态 DEFINE_EXECUTE_AT_END 对应时间步末，不能代替每轮耦合结束。以耦合器交换记录或驱动层同步为准，逐条对齐物理时间、耦合序号和内迭代号。

## report_api — Extracting an integral from a session

控制台打印可能只返回 None。先为指定面、相、量和报告类型建命名报告。核对版本后可试 `r=solver.solution.report_definitions.compute(report_defs=[name])`，先看 `type(r), r`。仅当实际返回是序列且首项按名给出单值列表时才取 `r[0][name][0]`。否则按实际结构取或读带表头的新报告文件。对照同一步同区域的界面报告和符号。

## job_validity — Batch completion and numerical acceptance

RPC 正常返回、退出码或单个事件均不能保证结果可用。捕获异常，求解前开启本次独立 transcript，异步回调只报信，主线程核实。区分可恢复警告和持续发散，致命事件未必涵盖数值警告。分短批核实实际步号、有限残差和关键场范围。失败或状态不明时停批，标记无效、保留可信检查点并禁止发布。

## advection_balance — Advection versus diffusion

先辨离散项。迎风阶数影响对流。平直稳态充分发展且横速为零时，流向导数为零，压梯与横向黏性扩散平衡，换阶可能无差异，仍有扩散离散误差。核对实际格式和原始精度，比较剖面与解析解，或另用有流向梯度的工况验证开关。

## high_order — Spatial order and stability

一阶耗散会抹平强梯度、掩盖分离或失稳，小残差不足以证明精度。用同一已收敛场逐项升阶，查高梯度、尾迹、间隙和接口的网格，比较载荷、压差、守恒及加密结果。旋转流先核对参考系和扭矩，若有持续周期性再对照物理瞬态。

## wall_heat — Thermal report and boundary conditions

分清壁温、近壁流温、截面体温与参考温度。局部 h=q″/(Tw−Tb)，温差接近零会放大噪声。核对热流是否含辐射、壁的哪一侧、方向、导热系数取值与长度定义。平均比值与比值的平均通常不同。按同一原始面值复算，避免从插值云图倒推。

## interfacial_step — Interface transport and time resolution

若界面运动控制步长，用界面局部相对速度、法向尺度和实际子步估位移占格数。外层步长、界面子循环和非线性迭代作用不同。再查表面张力及源项时间尺度。用同一物理时窗对比相存量、界面位置与时间步减半结果。

## scalar_hook — A source or flux in a transport equation

先写被挂接方程的守恒形式，辨明传递的是质量分数、通量还是每体积源。相方程与混合方程的密度、体积分数和源项不能重复乘。核对调用阶段和存储。用已知均匀输入，比较域内量变化和入口、出口、边界扩散及总源。

## rotor_clock — Speed, blade passing and physical step

用相对转速描述转静干涉。N 用 rpm，角速度为 2πN/60。固定探针面对 Z 个相同叶片的叶频为 Z|N|/60 Hz。区分单节距、整圈和统计周期，核对每步转角、每个周期的采样点与步长减半后的相位、载荷及平均值。

## phase_pressure — Phase change and pressure reference

比较绝对静压和当地温度对应的饱和压力，核查材料、物性范围、相分率与气核参数。绝压非正先查基准、量纲、初始化、局部场极值和求解异常。负表压本身不是汽化依据。用相库存、受影响区域和步长敏感性核实。

## forces — Force and normalization

先按同一物体、参考系和方向核对压力及黏性合力 F，用 F/(ρU²A/2) 独立复算。区分每单位深度、实际展长和投影面积。检查瞬时、均值、均方根与峰峰值，周期脱落时带符号平均可能接近零。比较频谱、统计时窗与尺度分辨，不能只比单元数。

## check_datum — Same pressure in a second basis

先判绝压还是相对哪一基准的表压，静压还是总压。给一组具体 Pa 数值，换基准时所有相关表压加 p操作旧−p操作新，回加核实绝压。复核压力相关物性，尤其不可压理想气体密度直接依赖操作压力。出口静压不要叠加切向动压。

## check_gradient — Sign and length

注明正方向。先核同一测压跨度 L 的正压降 Δp=p上−p下，再用 −(dp/ds)×单周期长度回算单周期压降。把 Pa/m 与 Pa 分开，未充分发展或含局部损失时不能按长度等比外推。

## check_sector — Passage to machine

扇区占比 f=θ/360°，整机给定的积分流率×f 得单扇区量，除以 f 反算，避免自动缩放后再次乘。体积流量须在同一状态核实。若求轴功率，用同一轴的有符号扭矩与角速度相乘，注明流体对轴还是轴对流体。

## check_thermal — Heat and dimensionless quantities

先把体积源×体积、面热流×面积换成 W，和焓流及储能变化对账。Nu=hL/λ，取同一侧，λ 用定义对应的物性。Fluent 2025 R2 的 Reference Values 没有单独的导热系数输入项，可用 hL/Nu 在非零处回查。

## check_turbulence — Turbulent quantities

先分百分数与小数，k=1.5(UI)² 的单位是 m²/s²，ε 是 m²/s³，ω 是 s⁻¹。用对应速度反算 I=√(2k/3)/U，区分显示用参考速度、局部速度和入口给定速度。核对时间索引端点及近零分母。

## check_observation — Program data

只用实际版本可核对的属性或签名。打印结构、维度、键或时间戳后再解包。至少用一个已知样本与同面、同单位、同方向、同步号的 GUI 读数或原始日志对账。结果缺失时不要用 0 填补。

## check_accounting — Counts and units

给出一个带单位的对账式。分清每步与累计、通量密度与净流率、质量与体积、二维深度与三维面积。按真实物理区间累加，按保存间隔取样时检查遗漏。缺值时保留式子，指出能检验预测的一个量。

## intake_control — Interfacial flow and feedback

液面下降、吸口淹没不足或局部旋涡会把气体带入，分相流量失真又可能使控制器加大抽吸。先固定温和驱动，观察吸口相分率、液位和液相净流量的先后变化。卷气仍在就查淹没与局部速度。仅闭环振荡则对齐物理步采样，缓升、限幅、减小增益，防积分饱和。同步核对相库存。

## motion_loop — Loads and coupled motion

在首个异常前对齐载荷、位移、回调次数与网格。用固定物体、单体规定小幅运动隔离流场及网格，再接回结构反馈。重叠网格查间隙、供体和孤立单元。校核受力面、方向、深度和质量刚度阻尼。每体独立存状态，同一步可重复调用，不可反复推进已提交状态。仅闭环失稳再查时滞、附加质量与耦合迭代。

## latent_feedback — Mass transfer and thermal response

相变速率改变库存与潜热，温度又反过来驱动相变。先按局部绝压核对饱和温度，查第一处异常的温度、相分率及源项符号。用封闭小算例单独检验传质和焓收支，或固定可控边界、只改一种系数。比较相质量变化与潜热量级，防止能量源重复计入。步长减半时比较同一物理时刻。

## thermal_path — Coupled thermal interface

先从发热处沿热路查到冷源。检查区域连通、两侧相邻单元、壁及阴影配对、导热率与单位。稳态无源无储能的理想接触，两侧同口径热流积分按各自外法向应相消。以已知温差的单层一维导热验证温降和热流，再逐一接回接触热阻、辐射或对流。区分界面断热与测面或符号不一致。

## source_loop — Source feedback and conservation

局部源项经场变量反馈放大时，先用已知常数代替反馈，在单区核对源项乘体积和净通量、累积量。再单独恢复变量依赖，找首次越界位置。核实源项单位、符号、挂接方程和线性化导数所对的变量。多相查线程和相分率是否被重复计入。只改松弛因子不能证明守恒。

## mesh_scale — Size, units and geometric similarity

导入后量已知长度，按目标长度除以当前长度求坐标倍率。缩到 p% 与缩小 p% 对应还原倍率 100/p 和 100/(100−p)，不要重复换单位。复核所有区域、间隙、首层高度、粗糙度和面积。缩放不改变单元数。若直接求缩尺模型，须另核相似准则、边界与物性。

## radiative_property — Surfaces and participating media

先问给值的物理定义和波段。介质体吸收系数为 1/m，表面吸收率无量纲。追踪实际受照面和覆盖层，太阳直射可见与红外分别按光谱给值。按所用辐射模型区别域内表面发射率与外界辐射边界。核对各波段吸收、反射、透射之和与整体热收支，不能仅凭数值填多个框。

## phase_flux — Phase fractions and section flow

明确要求局部、截面流动还是热平衡干度。流动干度 x=ṁ汽/(ṁ汽+ṁ液)，各相用同一截面 ∫αρuₙdA 或分相质量流量。滑移时即使按密度换成局部质量分数也不等于流动干度。回流要说明符号和分母。沿程与同位置的壁面量配对。焓平衡干度需当地压力下的饱和焓。

## script_clock — Applied controls and evidence of progress

TUI 方法按版本签名调用，给方法名赋值不代表求解器收到设置。用 settings 或日志回读首步。把已完成步数、剩余步数、总时长和起算时刻独立对账。区分步内迭代、物理步和写出频率。最后一行日志不证明停止原因，单独关闭输出重试，核对退出状态和资源。

## porous_law — Volume resistance and pressure loss

表观速度 U 下先化为 Δp/L=aU+b|U|U，再按同一物性取黏性阻力 a/μ 和惯性阻力 2b/ρ。注意试验系数是否已含床长或动压中的 1/2。Ergun 形式核实孔隙率和粒径。体阻力与薄层跳跃的长度输入不同。用实测速度回算总压差，扣除测压段额外损失。

## phase_energy — Thermal phase change

分清传质方向、过热与过冷的定义。饱和温度取当地状态对应值，初始过冷由液温相对饱和温度给出。经验传质系数属于时间尺度，两个方向不必相同，先核方程、单位和适用范围。用相库存、界面推进与热收支校准，并对时间步与网格做独立检查。

## time_average — Sampling a physical time window

判定保存的是瞬时值、累积统计还是一段历史。缺少起点累计量和权重时不能从全程均值唯一恢复子窗均值。若两端累计定义一致，用两端加权和之差除以权重差。变步长区分样本均值和时间积分平均。先对齐时间与缺失区间，再比较采样加密后的变化。

## check_scale — Verify the length twice

把两种可能的百分比写成尺寸或倍率并分别反算。长度放大 s，面积与体积分别按 s²、s³ 变化。平面二维的报告深度需单独核实。

## check_progress — Compare expected and recorded time

定步长时核算计划增量 NΔt，再用日志的 Δt实际平均=(t₂−t₁)/(n₂−n₁) 或已走加剩余步数反查。先排除起点偏移、变步长和提前停止。数值不符时明确指出差距。

## check_phase_rate — Flow target and sampling

体积流率先化 m³/s，用该相密度乘得目标 kg/s，与原给值算偏差。截面用带方向的分相净流量，平面二维核对深度。比较偏差与实测波动量级，再判断它能解释多少现象。
