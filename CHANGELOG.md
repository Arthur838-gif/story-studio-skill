# Story Studio 优化记录

## 2026-12-24 账号 SOP 落地 + 结尾段缩短

- 新建外部账号 SOP `~/workspace/your_files/kandong/SOP-看懂一点.md`（v2.0，原名一分钟博弈论改名并更新），补全定位/形态/音色/选题/角色/画风/合规/发布/交付；`references/three-lines.md`、`GUIDE.md` 的 SOP 路径引用同步指向新文件。
- 看懂一点第 6 段「收尾口号+下期钩子」由 130–150 秒（20 秒）缩短为 130–140 秒（约 10 秒），总时长 120–140 秒；配置与全部文档同步。
- 账号项目目录由 `yifenzhong-boyi` 改名为 `kandong`，`make_hook.py` 路径与环境变量 `KANDONG_DUO` 同步更新。

## 2026-12-24 待定清单全部定版（用户逐项确认）

- 看懂一点时长预算定版：六段 0–4 / 4–20 / 20–70 / 70–100 / 100–130 / 130–140 秒，总 120–140 秒；旁白约 500–550 字（以配音实测为准）。12 步时长表、Writing-DNA、混合形态规范、make_hook/make_outro 默认参数同步重排。
- 看懂一点口号落地「看懂一点，判断就稳一点」；旧「一分钟，换个角度看问题」「关注我，每天一分钟」等 1 分钟口径文案全部退役。
- 山海有灵账号参数定稿：头像/简介/栏目封面版式（见 `references/three-lines.md` 线一）。
- 水印三线全关（`config/tracks/*.yaml` 增加 `watermark: false`）。
- `references/three-lines.md` 待定清单清零：已无阻塞项。

## 2026-12-24 三线选题表接入（解决大部分待定项）

- 收录 `references/三线选题表.md`（前 20 期 + 21 期后扩容 + 月度排期），解决待定清单中的选题范围、口号、三线发布节奏与产能排期。
- `references/three-lines.md` 待定清单更新：看懂一点选题范围与口号、山海/心里发布节奏、心里贴图版不启用已定版；仍待定仅剩看懂一点 2–2.5 分钟内部时长分解、山海账号参数、心里水印开关。
- `config/tracks/` 三线配置回填：山海/看懂/心里发布节奏；看懂口号与选题混排（博弈约占四分之一）。

## 2026-12-24 TTS 真机接入（用户提供 API 文档后）

- 配音合成接通真实 TTS 服务：`POST /v1/audio/speech`（`moss-tts-2.0-flash-preview`），凭据只从环境变量 `MOSS_API_KEY` 读取，不落仓库；真机烟测通过（山海 voice_id 合成 4.32 秒，ffprobe 回读时长正常）。
- 音色设计能力补齐：`scripts/tts/tts_provider.py` 新增 `design_voice()`，`POST /v1/audio/voice/generations`（`moss-voice-design-2.0`），字段按 `references/three-line-voices.md`（`instruction`/`input`/`create_voice`），响应缺 `voice_id` 时显式报 `bad_response`；`config/tts.yaml` 增加 `voice_design` 块。
- 回归测试从 42 增至 46，全部通过（含音色设计 mock 测试与真机烟测）。
- 看懂一点 12 步时长表口径标注更新：2–2.5 分钟为目标，详细分段待 Vibe 样片定版后重排（不猜测未定值）。

## 2026-12-24 V2 Sprint 2–7（路由/状态/TTS/适配/校验/回归）

- Sprint 2：新增 `scripts/track_router.py`、`scripts/config_manager.py`（无依赖 YAML 子集加载），三线触发词与参数可机器读取，歧义路由显式报错。
- Sprint 3：新增 `scripts/tts/`（base/manager/tts_provider/provided_audio_provider），统一 TTS 结果、按线锁定 voice_id、缓存复用、瞬态重试、不静默换音色；真实合成调用待用户提供 API 文档后接入。
- Sprint 4：新增 `scripts/project_schema.py`（STORY_PROJECT.json v2 + v1→v2 无损迁移）、`scripts/asset_registry.py`（版本不可变、失败只重做单条、任务输入哈希幂等）。
- Sprint 5：新增 `scripts/track_adapters.py`（山海贴图 3:4/7 张校验、看懂 claims+图表代码渲染校验、心里 7 大区块+原创/心理健康边界校验）。
- Sprint 6：新增 `scripts/media_probe.py`（解码/时长/分辨率/帧率/采样率/黑帧/静音）、`scripts/validate_project.py`（统一校验入口 + `--delivery` 交付目录与 manifest.json）。
- Sprint 7：新增 `tests/`（38 个单元测试全通过）；README 目录/能力状态/测试/未实现清单同步更新。

## 2026-12-24 V2 Sprint 1（文档与配置统一）

- 重写 README：三线定位、能力状态分层（已实现/文档约定/外部依赖/规划中）、通用 TTS、目录结构、测试与未实现标注。
- 新增 `config/`：`studio.yaml`、`tts.yaml`、`validation.yaml`、`tracks/shanhai.yaml`、`tracks/kandong.yaml`、`tracks/xinli.yaml`，三线参数机器可读化。
- 新增 `references/three-line-voices.md`：三线音色锁定表（定版 voice_id、备选、主提示词、试听文本、执行规范、锁定与迁移规则）。
- 豆包 TTS 退役：删除 `scripts/doubao_tts.py`、`scripts/voice_settings.py`、`scripts/test_doubao_voice.py`、`references/doubao-voice.md`；新增通用 `references/tts-voice.md`。
- `setup_dependencies.py` 的 tts 特性改为外部 TTS + 音频校验工具，不再安装 websockets。
- 三线音色回填：山海 `fff33f31…`、看懂 `bec2109a…`、心里 `a3158572…`；`three-lines.md`、SKILL、知识线/哲思线模块文档、project-state、workflow-contract、production-templates、setup 同步更新。
- 看懂一点时长口径按三线定版更新为 2–2.5 分钟（知识线 12 步时长表仍待 Sprint 5 重排）。

## 2026-12-22 优化版（用户确认方向后合并）

- **生产契约**（references/workflow-contract.md）：文案+分镜先行、字数硬约束、逐镜配音、
  字幕逐字对齐、逐镜配图匹配旁白；一个项目单音色贯穿，逐镜情感在同一音色内变化；
  四道确认门；交付前契约校验（scripts/check_story_contract.py）。
- **模块划分表**写入 SKILL.md：每个模块的触发/不触发条件，防止调用串模块。
- **项目状态机**：stage_status 枚举、confirmed_decisions、next_question、角色锚点。
- **素材版本与重试**：版本不可变、失败只重试缺失镜、批量预案（2–50 主题先预案后生产）。
- **生产模板快照**：参数复制进项目后只读，改模板不影响已提交项目。
- **风格模板库扩至 17 个**：新增上美影手绘、水墨写意、复古胶片、暗黑漫画（待实测）。
- **动效与转场库**（motion-effects.md）：镜内运动/镜间转场/氛围叠加三层，题材预设，
  克制原则——一片 1 主转场 + 至多 1 点缀，题材外效果禁用。开源选型：FFmpeg xfade、
  gl-transitions（MIT）、DepthFlow 2.5D 视差（AGPL）、Editly/Remotion 备选。
- **可选模块**：发布元数据、平台合规扫描、运营数据分析（均用户要求时才调用）。
- **参考视频学习流程**（reference-video-learning.md）：抽帧/转录拆解八个维度，蒸馏为模板参数，
  样片验证后才升级为默认；学方法不复制素材。
- 配音后端：MOSS API 优先（已连接），豆包/自备音频可选，在线演示仅试听。
  MOSS 逐镜情感的 instruction 字段为未文档化行为，实测有效果，待用户 A/B 确认。

## 待办（等用户输入）

- 参考视频到位后按学习流程蒸馏，修订画风/动效/节奏模板。
- 新风格模板逐个实测后标 validated。
- 逐镜情感 instruction 的 A/B 听感确认。

## 2026-12-22 晚间 · 民间故事赛道

- 新增第三条写作赛道 `modules/folkstory-writing/`（GUIDE、Writing-DNA、开头钩子DNA、文章结构模板、选题母题库、语言DNA），面向视频号中老年受众：善恶因果、孝亲报恩、诚信积德、古代奇案、节气民俗、人生寓言；民俗惊悚为子型，仅用户明确要求原味试水时启用。
- 十分钟版六幕结构（旁白约2000–2200字、约55–60镜），画风绑定 healing-rural/shangmei-animation（温情）、monochrome-narrative（奇案）、ink-wash（民俗）、chinese-folk-horror（惊悚子型）。
- 合规边界写入赛道：鬼神只作传说氛围、标注虚构、不写迷信操作与养生功效。
- SKILL.md 模块划分与赛道表同步更新。

## 2026-12-23 · 知识科普赛道

- 新增第四条写作赛道 `modules/knowledge-writing/`（GUIDE、Writing-DNA、严谨规范、选题库、混合形态规范），账号「一分钟博弈论」：博弈论/经济学原理科普，只讲原理不荐产品，理财只讲规则算法。
- 严谨流程：先找源后写稿（定义以经典教材、数据以官方统计标年份口径）、每条建 claims.md 论断台账、假设明说、类比限定、不外推、反例自检、理财红线清单。
- 形态定版混合版（样片《囚徒困境》三版对比后选定）：图表镜代码动画（逐格点亮/高亮/箭头/框选，数字严禁 AI 生图）、场景镜 AI 图生视频（起始图按角色卡 7 项验收、每镜 1 个、失败回退静态图）、固定 3.2 秒片头拼接、固定 IP 角色蓝方·阿蓝/橙方·阿橙（角色卡为唯一标准源）、固定音色单音色贯穿、正式版 1080p + 小文件预览版（720x1280 crf26）双交付。
- 规格：一条一概念，约 60 秒、旁白约 220 字、约 7 镜，六段结构（钩子问题→场景设定→模型推演→反直觉结论→生活类比→收尾）。
- SKILL.md 模块划分、赛道表与 frontmatter 描述同步更新。

## 2026-12-23 · 知识赛道流程沉入技能本体

- 知识赛道 GUIDE 重写为自包含版：账号 SOP v1.0 的 12 步流水线（每步输入/输出/验收）、固定结构与时长预算（选题钩子约 4.7 秒/正片约 58 秒/品牌片尾 3.0 秒/合计约 65 秒）、交付四件套、验收清单汇总全部写入 `modules/knowledge-writing/GUIDE.md`，不读项目 SOP 也能执行。
- 明确分工：技能=通用流程与模板，账号 SOP=该账号参数源（音色/角色/口头禅等定版值，GUIDE 内附参数快照）；冲突时账号 SOP 优先并回改技能，改流程须用户确认并同步升 SOP 版本号。
- 图表动画模板库与钩子/片尾脚本沉入技能：GUIDE 步骤 4/6/10 与文件索引引用模块内 `chart-templates/`、`scripts/make_hook.py`、`scripts/make_outro.py`。
- SKILL.md frontmatter 描述与模块表/赛道表同步：知识赛道含图表动画模板库+钩子/片尾脚本+12 步流水线；旧描述「固定片头」更正为选题钩子开场+品牌片尾。其他赛道未改动。

## 2026-12-24 · 哲思赛道（哲学心理学线单开）

- 新增第五条写作赛道 `modules/philosophy-writing/`（GUIDE、Writing-DNA、视觉与剪辑规范、选题母题库），Tristan 确认单开一条线（此前为观察状态）。
- 形态经《他人即地狱》样片四版迭代验证：7 大视觉区块（痛点→命名→出处→故事→机制→纠偏→升华）、4:3 横版 1440×1080、片头 7 张闪切卡各 0.3 秒、出处块 AI 视频、故事块写实分镜四连（去贴纸/箭头/标签）、无水印。
- 音色定版 A 清亮青年（voice_id c8cfbac0…），语速约 260 字/分钟，650–750 字约 2 分 38 秒。
- 原创红线写入模块：借结构与节奏，不复制任何创作者的文案、素材、水印、形象。
- 账号名定版「心里有数」（2026-12-24）；待定：水印（先不要）、发布节奏、贴图版是否启用。

## 2026-12-24 三线整理
- 新增 references/three-lines.md：山海有灵/看懂一点/心里有数三主线路由、链路、共用层与待定清单。
- SKILL.md 描述/模块表/赛道表更新三线触发词，旧赛道标注归属。
- 品牌名一分钟博弈论→看懂一点（CHANGELOG 历史记录保留），SOP 文件头加改名说明。
