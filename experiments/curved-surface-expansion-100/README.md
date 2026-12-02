# 复杂曲面与安装接口组合训练

十种曲面主体与十种机械安装接口组成 100 类，每类 20 组训练和 3 组独立留出。所有候选由 CadQuery/OpenCascade 构建并进行 BRep 几何验收。

旧五类曲面的增强修复在历史留出上从 46/60 提高到 59/60，在独立新工况上从 30/40 提高到 39/40。新组合的四步规则与四步学习策略均通过 274/300，构建次数均为 978。三步规则通过 246/300。对其余 26 组已补验现有动作范围内的全部组合。

- [中文训练报告](report.md) · [汇总数据](summary.json) · [冻结权重](curved-combination-policy.json)
- [旧曲面通过率核验](gate/report.md) · [新组合未通过工况复核](failure-audit.json)
- [十件 STEP 样件](examples) · [训练与验收源码](source)
- [完整实验归档](AI-CAD-surface-expansion-100-2000.zip)包含逐案证据、旧策略回放输入和已回读验收的 STEP。

## 复现

在用于复现的检出中使用 Python 3.12 和 CadQuery 2.7.0。解压完整实验归档至 `workspace/curved-surface-expansion-bundle/`。将归档的 `experiment-source/` 中的 Python 文件放在 `workspace/curved-surface-expansion-100/`，将 `replay/curved-surface-training/` 放在与其同级的 `workspace/curved-surface-training/`。

从仓库根目录运行下面的命令。脚本会复用同一输出目录中匹配的检查点。最后一条命令将失败工况复核计入报告和归档。

```bash
python workspace/curved-surface-expansion-100/train_surface_expansion.py --out workspace/curved-surface-expansion-100/run-2000 --gate workspace/curved-surface-expansion-bundle/gate/lift-summary.json
python workspace/curved-surface-expansion-100/audit_holdout.py workspace/curved-surface-expansion-100/run-2000
python workspace/curved-surface-expansion-100/train_surface_expansion.py --out workspace/curved-surface-expansion-100/run-2000 --gate workspace/curved-surface-expansion-bundle/gate/lift-summary.json
```
