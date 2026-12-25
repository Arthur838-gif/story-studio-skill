# 动效与转场库（贴图号）

2026-12-22 调研合并。解决「只有推拉关键帧不够吸引人」：动效分三层——镜内运动、镜间转场、氛围叠加。
按题材选预设（motion_preset），写入项目 production_snapshot；分镜表可逐镜覆盖 `motion` / `transition_in`。

## 开源方案选型（2026-12-22 核对）

| 方案 | 协议 | 能力 | 在本 skill 的定位 |
| --- | --- | --- | --- |
| FFmpeg `xfade`（本机 9.1 已验证，58 种转场） | LGPL/GPL（随构建） | fade/wipe/slide/circleopen/pixelize/zoomin/hblur/dissolve 等，纯命令行 | **MP4 路径主力**：零新依赖，逐镜片段拼接时直接套 |
| gl-transitions（100+ GLSL 转场） | MIT（个别 BSD） | CrossZoom、GlitchMemories、DefocusBlur、BurnThrough、InkBleed 等高级 shader 转场 | **高级转场库**：经 Editly 或自写 WebGL 渲染接入 MP4 路径；引用时保留作者与协议头 |
| Editly（mifi/editly） | MIT | 声明式 JSON 剪辑，内置 gl-transitions、字幕、音频混音 | 可选渲染后端；维护较慢，接入前先小样验证 |
| DepthFlow（BrokenSource/DepthFlow） | AGPL-3.0（另有商业授权） | 单图深度估计 → 2.5D 视差运动，本地 GPU 渲染 | **镜内运动升级**：关键镜（开场/高潮/结尾）做视差；AGPL 注意分发义务，自用渲染成片无碍 |
| Remotion + @remotion/transitions | 自有协议（个人/≤3 人团队免费） | React 程序化视频、字幕动效、spring 动画 | 备选：字幕逐字动效强，但引入整套 Node 渲染链，暂不默认 |
| xfade-easing | MIT | 给 xfade 加缓动与移植的 GLSL 转场表达式 | 可选增强：转场手感调优时参考 |

剪映草稿路径说明：pyJianYingDraft 能写关键帧与部分入出场动画，但 shader 级转场无法完整写入草稿；
需要高级转场时走 MP4 路径渲染，或在草稿中用关键帧近似（缩放冲击、位移、透明度）并在交付说明中标注差异。

## 三层动效设计

### 1. 镜内运动（每镜必有，防静态感）

- 基础：缓慢推近/拉远/横移（现有规则，幅度按镜长）
- 升级：2.5D 视差（DepthFlow）用于开场、高潮、结尾等关键镜，每片 2–4 镜即可
- 呼吸感：极轻微缩放脉动 + 暗角呼吸，适合惊悚/悬疑长镜
- 焦点转移：模糊→清晰（rack focus 近似），用于揭示镜（掀帘、睁眼、转身）

### 2. 镜间转场（按叙事功能选，不随机）

| 叙事功能 | 推荐转场 | 实现 |
| --- | --- | --- |
| 时间流逝 / 回忆 | dissolve、fadegrays、DefocusBlur | xfade / gl |
| 惊吓点 / 反转 | 硬切 + 冲击缩放、GlitchMemories（短） | 关键帧 / gl |
| 场景转换 | wipe、slide、directionalwipe | xfade / gl |
| 进入梦境/幻觉 | CrossZoom、hblur、circleopen | gl / xfade |
| 章节/段落分隔 | fadeblack、BurnThrough、InkBleed | xfade / gl |
| 结尾收束 | fadeslow、circleclose | xfade |
| 日常推进 | fade（短，0.3–0.5s）或硬切 | xfade |

转场时长：常规 0.4–0.8s，段落级 0.8–1.2s；转场占用相邻镜显示时长，不改变配音与字幕时间轴。

### 3. 氛围叠加（整片统一，克制）

- 胶片颗粒、暗角、轻微色差：惊悚/民国/历史
- 雾气/尘埃/雨丝粒子叠加：民俗惊悚、武侠、末世（素材须自制或确认授权）
- 光晕/漏光：治愈、情感、回忆段落
- 扫描线/故障条：都市悬疑、科幻（仅转场瞬间，不常驻）

## 题材预设（motion_preset）

- `folk-horror`：慢推+呼吸暗角；主转场 dissolve，点缀 fadeblack（段落）/硬切冲击（惊吓点）；颗粒+雾叠加。禁用像素化、故障、滑屏
- `urban-suspense`：快切节奏；主转场 slide 或 wipe 二选一，点缀故障转场；轻微色差
- `xianxia`：横移+视差关键镜；主转场 dissolve，点缀 circleopen/CrossZoom；云雾叠加
- `healing`：慢拉远；主转场 fadeslow/dissolve，无点缀；漏光叠加
- `history`：稳推拉；主转场 fade/dissolve，无点缀；颗粒暗角。禁用故障类
- `children`：弹性缩放（spring 感）；主转场 slide，点缀 circleopen；明亮无暗角

新题材先套最接近的预设，成片验证后回写本文件。

## 克制原则（2026-12-22 用户确认，硬性）

实际成片不用堆动效。小样/演示可以罗列效果，成片必须收敛：

- **题材匹配优先于效果本身**：每个转场/叠加必须能回答「它属于这个题材的视觉语言吗、对应哪种叙事功能」；答不上来就不用，退回硬切或短叠化。题材外的效果一律禁用（例：民俗惊悚不用像素化/故障/滑屏，都市悬疑不用墨染/烧穿，治愈田园不用冲击缩放）。
- **一片只定 1 种主转场 + 至多 1 种点缀转场**（点缀只用于高潮/反转/段落分隔，≤2 次）；其余切点用主转场或硬切。同功能同转场，形成视觉语言。
- 镜内运动以慢推拉为底，视差/焦点转移只给关键镜（每片 2–4 镜）；氛围叠加整片只选 1–2 种且强度低。
- 动效服务叙事：观众应先记住故事，不是转场。宁可少，不可突兀。
- 字幕可读性优先：转场与叠加不遮挡字幕区，不与字幕同时大幅运动。
- 交付说明中写明本片 motion_preset、主转场、点缀转场及使用镜号，与 production_snapshot 一致。
