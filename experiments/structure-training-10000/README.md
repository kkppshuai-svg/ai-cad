# 100 类机械结构续训

本轮从已有的 100 类候选策略出发，每类新增 100 组训练任务和 12 组留出任务。历轮累计训练 20,000 组。这些实验使用参数化合成工况，通过 CadQuery/OpenCascade 构建候选并验收。实验权重独立保存，生产策略仍由原有发布流程管理。

- [中文实验报告](report.md) · [汇总数据](summary.json) · [候选权重](candidate-policy.json)
- [本轮 10,000 组完整归档](AI-CAD-100-families-training-10000.zip)，包括全部训练和留出候选及其验收记录、回归证据、种子、复现源码和 STEP 样件。
- [前七轮累计 10,000 组原始归档](AI-CAD-prior-10000-training-evidence.zip)，包括原始实验包和每包的训练数、类别数与 SHA-256。
- [本轮新增训练源码](source)

## 复现

使用本仓库和安装了 CadQuery 2.7.0 的 Python。将本轮归档内 `experiment-source/` 目录中的所有 Python 文件平铺放入仓库的 `workspace/structure-training-10000-replay/`，并把 `seed.json` 放在同一目录下。从仓库根目录运行以下命令。

```bash
python workspace/structure-training-10000-replay/run-10000.py --seed workspace/structure-training-10000-replay/seed.json --out workspace/structure-training-10000-replay/out
```

每类结束后单独写入检查点。中断后，用同一个种子和输出目录重新运行即可继续。
