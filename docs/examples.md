# 工程示例

新手先做一块带孔板，再看齿轮啮合和完整装配。下面把**能亲手复现的操作**、**研发截图**和**已经核对的几何结果**分开列出。

| 想看什么 | 从这里开始 | 已经确认什么 |
| --- | --- | --- |
| 第一个零件 | [Windows 5 分钟上手](https://github.com/kkppshuai-svg/ai-cad/blob/release/windows-x64-civil/docs/windows-quickstart.md) | [Windows 自动测试](https://github.com/kkppshuai-svg/ai-cad/actions/runs/47276622853)成功启动便携版，导出的带孔板 STEP 可读回为一个有效实体。 |
| 齿轮和减速机 | [正齿轮啮合](#渐开线正齿轮啮合) · [行星减速机](#行星减速机) | 可看参数和装配关系；下方区分概念预览和精确几何。 |
| 多零件与 STEP | [民用涡扇总装](civil-turbofan-fan.md) | 提供总装 STEP、渲染图和几何回读结果；未验证气动性能。 |

## 入门案例：带孔板

便携版内置一块 **40 × 30 × 6 mm** 的安装板，中央有一个 **Ø8 mm 通孔**。解压、双击 `启动AICAD.cmd`、点「加载带孔板示例」和「下载 STEP」，不需要配置 AI 模型。想先跑一遍，再看[操作步骤](https://github.com/kkppshuai-svg/ai-cad/blob/release/windows-x64-civil/docs/windows-quickstart.md)。

下面的截图用于展示研发中的模型和装配，不是制造或性能验收报告。

## 渐开线正齿轮啮合

![AI-CAD 渐开线正齿轮啮合示例](assets/examples/spur-gear-meshing.png)

展示两个参数化正齿轮及其啮合位置。界面同时呈现自然语言需求、特征 JSON 和三维结果，适合检查齿数、模数、中心距、齿宽与中心孔等输入是否保持一致。

## 行星减速机

![AI-CAD 行星减速机示例](assets/examples/planetary-reducer.png)

展示太阳轮、行星轮、内齿圈、行星架和外壳等多零件装配。正式验收还应检查齿数关系、目标传动比、同轴度、相位、啮合间隙、干涉和运动约束。

首个 [NVIDIA 原生 5:1 装配实例](native-planetary.md)使用 24T 太阳轮、36T×3 行星轮、96T 真实内齿圈和行星架，由 SMLib 构建并导出精确 USD BRep。齿面是渐开线的采样近似；输出实体与原始解析渐开线并非完全重合。

旧版 [`examples/planetary-reducer-5to1.json`](../examples/planetary-reducer-5to1.json)只作历史概念预览：外齿为梯形近似，内齿圈实际是圆环，20/30/80 齿不满足三个行星轮均布装配条件。它不构成已经验证的减速机。

## 谐波减速机

![AI-CAD 谐波减速机示例](assets/examples/harmonic-reducer.png)

展示谐波减速机概念装配及透明工程查看。该示例主要证明多层结构表达和装配预览能力；柔轮变形、齿形接触、材料疲劳、刚度和传动误差仍需专用仿真与试验验证。

## 民用涡扇主风扇

从一片带平台和燕尾榫根的扫掠扭转叶片，扩展到 18 片叶片、轮盘和整流罩的分件装配。 [查看总装渲染、STEP 样件与几何回读](civil-turbofan-fan.md)

## 使用边界

- 截图中的界面状态与文字属于当次研发记录，可能与后续版本不同；
- 三维预览用于审查，不是几何权威源；
- 参数化计划和成功修订的 STEP/BREP 才是几何交付依据；
- 机械性能结论不得仅凭截图或视觉审查得出。
