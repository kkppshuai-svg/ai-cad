# AI-CAD 多结构续训 · 1,000 组

从 500 组候选权重出发，为同样的 8 类结构各增加 125 组。实际构建 2750 个训练候选并更新 Q 表 2750 次。冻结权重后，在全新 128 组留出任务上实际构建 352 个候选。对相同任务，每个策略只提交一个首选给同一几何和工程门禁。逐个试完全部候选得到本次选项空间的通过上限。

| 结构 | 新增训练组 | 更新 | 起始策略 | 续训策略 | 实测上限 | CAD 示例 |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| 安装板 | 125 | 375 | 10/16 | 13/16 | 13/16 | [STEP](examples/mount.step) |
| 矩形悬臂支臂 | 125 | 375 | 16/16 | 16/16 | 16/16 | [STEP](examples/beam.step) |
| 多孔安装法兰 | 125 | 375 | 16/16 | 16/16 | 16/16 | [STEP](examples/rotary_flange.step) |
| 轴用台阶隔套 | 125 | 375 | 16/16 | 16/16 | 16/16 | [STEP](examples/shaft_spacer.step) |
| 直线滑轨与滑块 | 125 | 250 | 16/16 | 16/16 | 16/16 | [STEP](examples/linear_guide_slide.step) |
| 叉耳、舌板和销轴 | 125 | 250 | 16/16 | 16/16 | 16/16 | [STEP](examples/clevis_pin.step) |
| 直角支座 | 125 | 375 | 16/16 | 16/16 | 16/16 | [STEP](examples/angle_bracket.step) |
| 轴夹环 | 125 | 375 | 16/16 | 16/16 | 16/16 | [STEP](examples/shaft_collar.step) |
| **合计** | **1000** | **2750** | **122/128** | **125/128** | **125/128** | |

安装板增加了四调节槽。使用原有的销全行程扫掠和垫圈端点压紧面积检查，并保留各任务的原始门槛。新留出集有 6 个四销滑动任务，四槽本身通过 3 个，为现有两种选项均不合格的任务增加了 3 个合格选项。[四槽通过示例](examples/mount-four-slots.step)

在此前两轮各 64 组的留出数据上复核历史证据。200 组实验的留出通过数从 62 变为 62，300 组实验从 62 变为 62。仅当新首选缺少历史实测时才补建候选。此前已通过但本轮首选不通过的任务为 0，新留出集中对应数量为 0。

累计 1500 组训练和 4063 次奖励更新。本批、前两批训练和留出任务在每类内互不重叠。逐条奖励回放与候选 Q 表一致，8 类代表 STEP 和报告列出的四槽示例均经过回读。这里记录的是合成任务下的 CAD 数字核查，实体使用确认留给实测。候选权重作为离线实验产物独立保存。

## 复现

在仓库配置 CadQuery/OpenCascade 后，从仓库根目录执行。

```powershell
python experiments/structure-training-1000/train-1000.py --seed experiments/structure-training-1000/seed.json --out workspace/structure-training-1000-replay --workers 4
```

[完整逐案证据](AI-CAD-structure-training-1000.zip) · [汇总](summary.json) · [起始输入](seed.json) · [候选权重](candidate-policy.json)
