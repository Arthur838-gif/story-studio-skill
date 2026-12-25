# 🎬 Story Studio · 故事工坊（V2）

**从「选题 → 文案 → 配音 → 配图 → 成片」的中文短视频内容生产 Skill。**

[![License: CC BY-NC-SA 4.0](https://img.shields.io/badge/License-CC_BY--NC--SA_4.0-lightgrey.svg?style=flat-square)](LICENSE)

Story Studio 是给 AI Agent（Codex、Claude Code、Cursor 等）使用的内容生产技能包。它把写作、配音、字幕、配图、动效与成片编排放进一个入口，并用同一套生产契约把三条内容主线管起来。

## 项目定位

账号矩阵定版为 **三条主线**，业务规则以 [`references/three-lines.md`](references/three-lines.md) 为准；旧写作赛道保留为三线的写作 DNA 来源，不删除。

| 主线 | 形态 | 写作来源 | 音色（2026-12-24 定版） |
| --- | --- | --- | --- |
| **山海有灵** | 9:16 视频约 60 秒 + 3:4 贴图双形态（默认 7 张） | `folkstory-writing`（人间有灵季） | 玄说 `fff33f31…` |
| **看懂一点** | 9:16 代码动画为主，约 2–2.5 分钟 | `knowledge-writing` | 明快探索者 `bec2109a…` |
| **心里有数** | 4:3 大区块叙事，约 2.5–3 分钟（7 大区块） | `philosophy-writing` | 沉静共情 `a3158572…` |

三线音色的完整提示词、试听文本与执行规范见 [`references/three-line-voices.md`](references/three-line-voices.md)；机器可读参数见 [`config/tracks/`](config/tracks/)。

## 能力状态标注

本文档严格区分以下四类状态，**不把规划中的能力写成已实现**：

- **已实现**：代码可实际运行。
- **文档约定**：只有流程与规则，没有完整程序实现，由 Agent 按文档执行。
- **外部依赖**：需要外部软件、服务或人工操作。
- **规划中**：本次或后续准备开发。

## 通用生产链路

每条主线共用同一骨架（差异见各线配置与模块）：

```text
选题 → 核源台账 → 文案+分镜（第一步必要产物）→ 配音（单音色逐镜合成）
→ 字幕逐字对齐 → 逐镜配图 → 组装 → 契约校验 → 多平台版本 → 发布包
```

硬性规则见 [`references/workflow-contract.md`](references/workflow-contract.md)：文案+分镜先行、字数硬约束、一个项目单音色贯穿、逐镜情感、四道确认门、交付前校验。

## 三条主线

### 山海有灵

- 内容：山海异兽、神话人物、山海地理、聊斋、搜神、封神、人间有灵（民间故事）。
- 形态：视频约 60 秒 9:16；贴图 3:4 1080×1440 默认 7 张，一次生产双交付。
- 画面：水墨重彩国风，异兽形象跨镜一致；核源要求原文出处与传说依据。

### 看懂一点

- 内容：Vibe 知识概念可视化，覆盖博弈论/物理/数学/心理学/经济学概念。
- 形态：约 2–2.5 分钟 9:16，全程代码动画为主；数字严禁 AI 生图。
- 核源：最严，source-first + claims 台账；金融红线见 `knowledge-writing/严谨规范.md`。

### 心里有数

- 内容：哲学心理学，7 大区块结构（痛点→命名→出处→故事→机制→纠偏→升华）。
- 形态：约 2.5–3 分钟 4:3，大区块静态停留 + 字幕驱动。
- 红线：文案/金句/视觉全原创，不复制任何创作者内容；不做心理诊断。

## 目录结构

```text
story-studio/
├── SKILL.md                      # Agent 总控指令与路由
├── README.md                     # 项目说明
├── CHANGELOG.md                  # 变更记录
├── config/                       # 三线机器可读配置（V2 新增）
│   ├── studio.yaml
│   ├── tts.yaml
│   ├── validation.yaml
│   └── tracks/
│       ├── shanhai.yaml
│       ├── kandong.yaml
│       └── xinli.yaml
├── references/                   # 业务规则、契约、音色锁定表
│   ├── three-lines.md            # 三线链路定版
│   ├── three-line-voices.md      # 三线音色锁定表（定版）
│   ├── workflow-contract.md      # 生产契约
│   └── ...
├── scripts/                      # 运行时、路由、状态、TTS、校验、环境初始化
│   ├── studio_runtime.py         # 用户级运行时与工具发现
│   ├── track_router.py           # 三线识别（V2）
│   ├── config_manager.py         # config/*.yaml 加载（V2）
│   ├── project_schema.py         # STORY_PROJECT.json v2 与迁移（V2）
│   ├── asset_registry.py         # 素材版本与任务幂等（V2）
│   ├── media_probe.py            # ffprobe/ffmpeg 媒体检测（V2）
│   ├── validate_project.py       # 统一校验入口 + 交付清单（V2）
│   ├── check_story_contract.py
│   ├── check_handoff.py
│   ├── bootstrap_environment.py
│   └── tts/                      # 统一 TTS 接口（V2）
├── tests/                        # 单元测试（V2）
└── modules/                      # 生产模块
    ├── folkstory-writing/        # 山海有灵·人间有灵季写作 DNA
    ├── knowledge-writing/        # 看懂一点（含 chart-templates/ 代码动画）
    ├── philosophy-writing/       # 心里有数（7 大区块）
    ├── history-writing/          # 旧赛道：历史叙事
    ├── characterstory-writing/   # 旧赛道：人物故事
    ├── history-image/            # 分镜配图与 17 个风格模板
    └── render-history-video/     # 时间轴、动效、剪映草稿/本地渲染
```

## 安装与初始化

安装与依赖初始化按 [`references/setup.md`](references/setup.md) 执行，由 Agent 调用 `install.*` 与 `scripts/bootstrap.*` 完成；只写稿时不安装媒体组件。

- **已实现**：用户级便携环境（Python 3.11、Node/Coli、FFmpeg、pyJianYingDraft），不改全局 PATH，不把路径写回技能目录。
- **外部依赖**：剪映专业版、Coli 模型、宿主生图工具、TTS 服务需用户开通或授权。

## 配音（TTS）

配音统一标注为 **TTS**，不绑定单一厂商：

- **TTS 服务**：三线音色已定版（`references/three-line-voices.md`），逐镜合成，镜时长 = 该段音频实测时长；一个项目一个 voice_id，禁止混用或替换。
- **用户自备 MP3**：核验后用本地 Coli 转录对齐。

豆包 TTS 已按用户决定退役，相关脚本与文档不再保留（见 CHANGELOG）。TTS 服务凭据从环境变量 `MOSS_API_KEY` 读取，不写入仓库或项目文件。

## 质量检查

- **已实现**：`scripts/check_story_contract.py`（契约校验）、`scripts/check_handoff.py`（交接校验）、`scripts/media_probe.py`（媒体检测）、`scripts/validate_project.py`（统一入口）、模块级 `check_balance.py` / `check_pacing.py`（配平与节奏）、Coli 转录对齐。
- **文档约定**：发布元数据、合规扫描、运营分析为可选流程，用户要求时才执行。
- **规划中**：审美、情绪表达与事实合理性仍需人工确认。

## 交付

- **已实现**：剪映专业版草稿（可编辑）与显式请求下的本地 FFmpeg 渲染。
- **文档约定**：小预览（720 宽 crf26 <10MB）+ 正式版 + 封面 + 发布包。
- **已实现**：`validate_project.py --delivery` 生成统一 `delivery/` 目录与 `manifest.json`。

## 测试

运行方式（需要 Python 3.10+）：

```bash
python3 -m unittest discover -s tests
PYTHONPATH=scripts python3 -m unittest scripts.test_setup_dependencies scripts.test_bootstrap_environment
(cd modules/history-image/scripts && PYTHONPATH=. python3 -m unittest test_transcription)
(cd modules/render-history-video/scripts && PYTHONPATH=. python3 -m unittest test_alignment)
```

- **已实现**：三线路由、配置加载、TTS Manager、项目 schema、素材版本、三线适配、媒体探针、统一校验入口的单元测试；以及运行时、依赖安装、转录、对齐、节奏等既有测试。
- **规划中**：Mock 集成测试与三线全流程回归。

## 尚未实现

- 真实 TTS 合成已接入并完成真机端到端验证（`scripts/tts/tts_provider.py`，凭据读环境变量 `MOSS_API_KEY`）；音色设计 `design_voice()` 已实现，未做真机创建音色的计费验证。
- 知识线 12 步流水线的时长预算仍为旧版约 65 秒（约 220 字/约 7 镜），需待 Vibe 样片确认新字数、镜数与分段时长后按 2–2.5 分钟重排。
- 断点恢复执行器、自动发布与账号数据闭环仍处于文档约定阶段。

## 依赖与隐私

- 运行配置与密钥保存在技能目录之外的用户数据目录；API Key 不写入仓库、项目 JSON 或日志。
- 语料库仅用于叙事结构与写作技法学习，不直接作为已核实的历史事实。

## 致谢

- [pyJianYingDraft](https://github.com/GuanYixuan/pyJianYingDraft)（Apache-2.0）：剪映专业版草稿结构。
- [Coli](https://github.com/marswaveai/coli) & [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)：本地离线语音识别。
- [uv](https://github.com/astral-sh/uv)、[Node.js](https://nodejs.org/)、[FFmpeg](https://ffmpeg.org/)、[Pillow](https://python-pillow.github.io/)、[NumPy](https://numpy.org/)：环境与媒体处理底座。

## 赞赏支持

本项目赞赏将全部捐献给山区儿童及重病患者，用于公益助学与医疗救助。

<div align="center">

| 微信赞赏码 | 支付宝赞赏码 |
| :---: | :---: |
| <img src="assets/sponsor/wechat-pay.png" width="220" alt="微信赞赏码"/> | <img src="assets/sponsor/alipay.png" width="220" alt="支付宝赞赏码"/> |

</div>

## 联系方式

- 微信：muyu1888（备注：Story Studio 或自媒体创作）
- 邮箱：`lukonn@163.com`
- 问题反馈：<https://github.com/konlu/story-studio/issues>

## 许可证

- 代码与技能规范：[CC BY-NC-SA 4.0](LICENSE)。
- 内置语料仅用于学习研究；第三方依赖遵循各自开源许可证。
