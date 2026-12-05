# 民用涡扇主风扇

这是一个从单片叶片到整圈风扇的 CadQuery/OpenCascade 建模案例。11 道截面放样形成 B 样条叶身，单片含平台、叶颈和轴向燕尾榫根。18 片同型叶片绕 Z 轴等距安装，轮盘和圆鼻整流罩分别建模。图中的材质和灯光由 Blender 加到同一组 CAD 导出的网格上。

这组主风扇也装入了[民用涡扇发动机整机案例](civil-turbofan-engine.md)，可查看完整外观、结构剖视和双轴运动演示。

![18 片主风扇正视、榫槽示意和独立叶片](assets/examples/civil-fan/structure.png)

<img src="assets/examples/civil-fan/blade.jpg" alt="单片主叶片的曲面、平台和燕尾榫根" width="365">

## 几何回读

| 项目 | 回读或测量结果 |
| --- | ---: |
| 叶片数及等距角度 | 18 片 × 20° |
| 叶尖回转直径（导出网格） | 约 651.35 mm |
| 总装 STEP 有效实体 | 20 |
| 相邻叶片最小距离 | 约 6.24 mm |
| 最大静态部件交叠体积 | 0 mm³ |

在 B 样条叶面取点测得两个主曲率均非零。移开整流罩后检查了六个轴向装入位置，叶片与轮盘的交叠量均为零。尺寸为本案例设定的概念参数，核验范围为 CAD 几何、静态配合和轴向位置抽样。构型参考 [NASA Glenn 的涡扇说明](https://www.grc.nasa.gov/www/k-12/airplane/aturbf.html)。

[总装渲染](assets/examples/civil-fan/assembly.jpg) · [单片 STEP](assets/examples/civil-fan/fan-blade.step) · [总装 STEP](assets/examples/civil-fan/fan-rotor-assembly.step) · [几何核验数据](assets/examples/civil-fan/geometry-readback.json) · [完整模型包](assets/examples/civil-fan/civil-turbofan-fan.zip)

完整模型包包含分件和总装 STEP、STL、Blender 工程、出图及参数化源码。解压后，可用安装了 CadQuery 2.7 的 Python 运行 `python assemble_fan.py` 复建。
