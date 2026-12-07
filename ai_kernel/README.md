# AI CAD · 面向 AI 的建模内核接口 v0.1

第一版不是重写 OpenCascade。几何计算仍由 CadQuery / OCCT 负责，这一层把「做一个四孔安装板并验收」封装成一个 AI 可以直接调用的任务。没有 GUI，也不需要让 AI 操作面、草图或鼠标。

## 五分钟上手

推荐 Python 3.12，在解压目录运行：

```sh
python -m venv .venv
# Windows:
.venv\Scripts\python.exe -m pip install -r requirements.txt
# macOS / Linux:
.venv/bin/python -m pip install -r requirements.txt
```

用对应环境里的 Python 执行下列命令。输出目录必须尚不存在：

```sh
python kernel.py examples/plate-fail.json --out run-fail
python kernel.py examples/plate-pass.json --out run-pass
python -m unittest -v
```

- 输入是 JSON（也支持把文件名换成 `-` 从 stdin 读取）。`part` 是这次尝试的参数，`requirements` 是不应由 AI 擅改的验收要求；全部长度用 mm。
- 输出为 `plate.step` 和 `report.json`。程序先查原生 BRep，再读回 STEP 重测横向孔距、纵向孔距和孔径。几何有效不等于尺寸合格。
- 命令行退出码：`0` 合格，`2` 已生成但尺寸超差，`1` 输入、几何或 I/O 错误。输入处理等早期错误在 stdout 返回 JSON，不一定写文件。
- 失败示例：孔距要求 40 ± 0.2 mm，实测 40.35 mm，超出上限 0.15 mm；建议修改候选参数 `/part/pitch_x` 为 40，再用原验收要求重跑。不会隐式改参数或放宽公差。
- `samples/` 有实跑的对照 STEP 和 JSON。

## 让 AI 通过 MCP 调用

这是本地 stdio 服务，不联网。支持本地 MCP 的客户端可配置：

```json
{
  "mcpServers": {
    "ai-cad-kernel": {
      "command": "/绝对路径/.venv/bin/python",
      "args": ["/绝对路径/mcp_server.py", "--out-root", "/绝对路径/cad-runs"]
    }
  }
}
```

Windows 用 `.venv\Scripts\python.exe` 的绝对路径（JSON 内反斜杠需转义）。工具名是 `build_mounting_plate`，输入为示例 JSON 的 `part` 和 `requirements` 两个字段。每次调用单独写入一个新目录；路径由运行服务的宿主配置，不由模型指定。先在同一台机器上看文件。不要将这个原型直接暴露成公共服务。

## 范围

仅支持中心对齐的矩形板与 2×2 同径通孔。不支持任意 BRep 导入审查、自由曲面、GD&T、受力或可制造性认证。本版只验收示例定义的三项尺寸。测试在 Linux 云端执行，覆盖 CLI 与真实 MCP 协议；未在 Windows 或 Codex 桌面亲自注册。
