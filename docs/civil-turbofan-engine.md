# 民用涡扇发动机整机概念装配

整机使用 AI-CAD 的 CadQuery/OpenCascade 后端建模，装入已有的 [18 片主风扇](civil-turbofan-fan.md)。模型包含短舱、内外涵道、高低压压气机、环形燃烧室、高低压涡轮和尾喷管。剖切版打开部分壳体，露出两根同轴转子和气道内部。

![修正版民用涡扇发动机结构剖视及部件标注](assets/examples/civil-engine/cutaway.png)

![修正版民用涡扇发动机完整外观](assets/examples/civil-engine/assembly.png)

## 燃烧室接口修订与核验

高压压气机出口的扩压段改为曲面过渡，与燃烧室承力外壳接合。带通孔的进口环与内、外火焰筒贴合。整机 STEP 回读确认了该区域 5 处接合面的贴合状态，15 对零件的重叠体积均为 0 mm³，16 个进气通孔全部贯通。

| 项目 | STEP 回读结果 |
| --- | ---: |
| 整机最大直径 | 760 mm |
| 整机长度 | 1,086 mm |
| 子装配数 | 两版各 12 个 |
| 有效实体数 | 两版各 560 个 |

尺寸和级数用于概念展示，核验范围为 CAD 几何及选定接口的静态配合。[几何核验 JSON](assets/examples/civil-engine/geometry-validation.json)

## 模型和运动演示

- [完整整机 STEP](assets/examples/civil-engine/assembly.step)
- [结构剖切 STEP](assets/examples/civil-engine/cutaway.step)
- [双轴离线兼容演示 HTML](assets/examples/civil-engine/motion-compatible.html)

下载 HTML 后在本地浏览器中打开，可拖动视角、缩放、切换完整外观和剖视，或暂停运动。低压轴带动主风扇、低压压气机和低压涡轮，高压轴带动高压压气机和高压涡轮。两轴可分别调速，默认演示转速为 24 和 48 转/分。兼容版使用简化的 CAD 网格，通过 Canvas 2D 离线显示。
