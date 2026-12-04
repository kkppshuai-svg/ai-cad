# AI CAD Windows 便携版：5 分钟上手

**目标：不用 API Key，做出第一块带孔板，下载一个能在 CAD 软件里打开的 STEP 文件。** 适用 Windows x64。五分钟从 ZIP 下载完成后算起。

| 时间 | 照着做 |
| --- | --- |
| 0–1 分钟 | [下载 Windows x64 便携 ZIP（v0.1.0-windows.5）](https://github.com/kkppshuai-svg/ai-cad/releases/download/v0.1.0-windows.5/AI-CAD-Windows-x64.zip)。右键 ZIP → **全部解压**，放在有写入权限的目录。不要下载 Releases 里的 `Source code`，也不要在压缩包里直接运行。 |
| 1–2 分钟 | 双击解压目录里的 `启动AICAD.cmd`。浏览器没有自动打开，就复制启动窗口显示的本机地址。便携包已经带了示例所需的运行环境。 |
| 2–3 分钟 | 点击 **加载带孔板示例**。不用登录模型提供器，也不用填 API Key。看到一块 **40 × 30 × 6 mm** 的板，中央有一个 **Ø8 mm 通孔**，就找对了。 |
| 3–4 分钟 | 预览出来后点 **下载 STEP**。到浏览器的下载列表确认文件是 `.step`，不是 STL。 |
| 4–5 分钟 | 想核对几何时，在**审查范围**选 **仅核对几何证据**，再点 **统一审查**。看报告里的几何结果；有模型预览并不等于经过视觉审查或生产验收。 |

**如果卡住：** 页面打不开，先看启动窗口里的地址和 `logs/ai-cad-error.log`；如果模型预览后没有 STEP，请确认几何内核选的是 **CadQuery**，然后重新加载示例。退出时可在同一目录打开 PowerShell，运行 `.\启动AICAD.cmd -Stop`。

这个示例走内置几何流程。想用自然语言设计新零件，或做完整视觉审查，再按[安装与运行](getting-started.md)设置模型提供器。

[版本说明和校验文件](https://github.com/kkppshuai-svg/ai-cad/releases/tag/v0.1.0-windows.5) · [上一版 Windows 验收记录](https://github.com/kkppshuai-svg/ai-cad/actions/runs/47276622853)
