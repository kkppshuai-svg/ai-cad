# 安装与运行

[中文首页](../README.zh-CN.md) · [English guide](getting-started.en.md)

## Windows x64 便携安装

第一次使用？先看 [Windows 5 分钟上手](windows-quickstart.md)，用内置带孔板练习启动、审查和导出 STEP。

1. 在 GitHub 的 Releases 页面下载 `AI-CAD-Windows-x64.zip`，解压到可写目录。[GitHub Releases](https://github.com/kkppshuai-svg/ai-cad/releases)
2. 双击 `启动AICAD.cmd`。脚本启动本机服务并打开浏览器，控制台会显示实际地址。
3. 点击 **加载带孔板示例**，查看模型并下载 STEP。便携包带有 Node.js、Python 和 CadQuery，此示例可离线运行。

升级时把新版解压到新目录。旧目录保存已有模型和记录，可按需迁移 `assemblies/`、`renders/`、`workspace/` 和本机配置。

## 1. 环境要求

| 组件 | 要求 | 用途 |
| --- | --- | --- |
| 操作系统 | Linux 或 Windows x64 | 本节为源码运行要求 |
| Node.js | 20 或更高版本 | Web 服务、前端依赖和测试 |
| Python | Windows 使用 64 位 Python 3.12。Linux 使用支持 `venv` 的 Python | CadQuery、OCP 和训练脚本 |
| 模型提供器 | AI 功能需要配置 | 默认 Codex，支持按配置使用 DeepSeek；确定性示例无需 AI 调用 |
| USD BRep | 可选，独立 Python 3.12 环境 | NVIDIA 原生实体与精确 USD 导出 |
| FreeCAD | 可选，提供 `freecadcmd` | FCStd/FreeCAD 桥接与后续编辑 |

## 2. 获取源码

```bash
git clone https://github.com/kkppshuai-svg/ai-cad.git
cd ai-cad
```

## 3. 安装依赖

Linux：

```bash
npm ci
bash scripts/setup_cadquery_env.sh
```

脚本创建 `.venv-cadquery/`，安装 `requirements-cadquery.txt`，并在缺失时生成 `.env.local`。机器专用路径应写入 `.env.local`，不要写入代码默认值。

Windows 源码目录中运行：

```powershell
.\启动AICAD.cmd
```

首次启动会安装锁定的 Node.js 包并创建 CadQuery 虚拟环境。之后会复用已安装依赖。源码更新时，在同一目录依次运行 `.\启动AICAD.cmd -Stop`、`git pull --ff-only` 和 `.\启动AICAD.cmd`，脚本会补齐变化的依赖。

确认关键程序：

```bash
node --version
.venv-cadquery/bin/python -c "import cadquery; print(cadquery.__version__)"
codex --version
freecadcmd --version
```

FreeCAD 为可选项；未安装时基础 CadQuery 构建仍可运行，但相关桥接产物可能不可用。

## 4. 启动与停止

```bash
bash launch-ai-cad.sh  # Linux 后台启动并打开浏览器
npm start              # 前台启动，便于查看日志
npm run dev            # Node watch 模式
bash stop-ai-cad.sh    # Linux 停止后台服务
```

默认地址为 `http://127.0.0.1:3101`。Windows 以启动脚本输出的地址及日志位置为准。

Windows 可用 `.\启动AICAD.cmd -Stop` 停止当前目录启动的服务。启动错误会写入 `logs/ai-cad-error.log`。

## 5. 首次验证

先在页面点击“加载带孔板示例”。该路径使用确定性特征计划，无需调用 AI。点击“统一审查”时，可选择“仅核对几何证据”；完整交付范围还会调用视觉提供器。

未配置 USD BRep 时使用 CadQuery。配置 `USD_BREP_PYTHON` 指向已安装 `requirements-usd-brep.txt` 的 Python 3.12 环境后，可选择 NVIDIA 原生模式；可用时默认选用，用户选择会保留。安装和当前特征范围见 [USD BRep 接入](usd-brep.md)。

```bash
npm run check
curl http://127.0.0.1:3101/api/status
```

在界面输入：

```text
生成一个 80 × 50 × 8 mm 的矩形安装板，中心有一个直径 10 mm 的贯穿孔，四角各有一个直径 5 mm 的安装孔，孔中心距相邻边 8 mm。
```

CadQuery 参数化构建可产生修订、特征树、验证摘要和 STEP；NVIDIA 原生预览产生精确 USD BRep 和 STL，不提供 STEP/FCStd。`assemblies/` 保存构建证据。模型已显示不等于完整交付通过，以[统一审查](unified-brep-review.md)的几何和当前视觉结论为准。

## 6. 常见问题

### 页面显示 API route not found

通常是浏览器连接了旧服务或错误端口。重新运行当前目录的启动脚本，并打开它输出的地址。

### Codex 提示未知 feature flag 或 reasoning effort

检查 `CODEX_BIN` 是否指向当前登录且版本匹配的 Codex CLI。先运行 `codex --version`，再查看 `/api/status` 的 `codexBin`、`codexModel` 和 `codexReasoningEffort`。

### 构建失败但界面仍有预览

失败预览是诊断证据，不代表修订已通过。以 `validationReport.blockingErrorCount` 和当前修订状态为准。

### 端口被占用

后台脚本会在有限候选端口中寻找当前版本服务。前台启动时可在 `.env.local` 设置其他 `PORT`。
