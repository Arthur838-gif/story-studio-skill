# 图表动画模板库（知识科普图表镜）

混合形态（动画图表 + AI 场景）中**图表镜**的代码动画模板，源自样片《囚徒困境》
`anim/render_anim.py` / `edit/make_matrix.py` 并参数化。统一规格：1080×1920、30fps、
奶油底 `#F8F6F0` + 深蓝墨 `#232D41` 标题栏 + 蓝 `#1D78DB` / 橙 `#FF8228`
（与阿蓝阿橙主色一致）；图表区在画面上 2/3，**下方 y≥1520 为字幕安全区，不放元素**；
中文 Noto Sans CJK。输出带静音音轨的 mp4，方便与旁白轨 acrossfade 拼接，旁白另行混入。

> ⚠️ **数字严禁 AI 生图**：收益矩阵、曲线、柱状图等一切带数字/文字的图表镜
> 必须用本目录模板代码渲染。AI 生图会写错数字与汉字，且无法逐格核对。
> 所有数值须先经论断台账核源（见 `../严谨规范.md`），与旁白逐字一致，
> 渲染后抽帧逐格目检再组装。动画时点对齐该镜旁白：说到哪格亮哪格，不提前剧透结论。

## 模板一览

| 模板 | 用途 | 典型选题 | 动画 |
|------|------|----------|------|
| `matrix_anim.py` | 收益矩阵（2×2 或 N×M） | 囚徒困境、智猪博弈、斗鸡博弈、价格战 | 逐格弹出 → 列变色+箭头+呼吸高亮推演 → 均衡框选+对勾+标签 |
| `curve_anim.py` | 曲线图（单/多曲线） | 复利、供需、边际递减、学习曲线 | 逐点一笔笔画出+笔尖圆点 → 终点数值气泡；可选交点标记（均衡点） |
| `bar_anim.py` | 对比柱状图 | 两种选择代价对比、机会成本、沉没成本 | 逐根生长 + 柱顶数字滚动 → 可选高亮框+标签 |

三模板均支持 `--config <json>` 配置文件（字段同参数名，CLI 参数优先），
`--dur` 时长秒、`--fps`（默认 30）、`--out` 输出路径为共同参数。

## matrix_anim.py 收益矩阵

```bash
python3 matrix_anim.py --title "囚徒困境 · 刑期表" \
    --rows "甲抵赖,甲坦白" --cols "乙抵赖,乙坦白" \
    --values "甲 1年/乙 1年;甲 4年/乙 释放|甲 释放/乙 4年;甲 3年/乙 3年" \
    --highlight-order "0,0;1,1;1,0;0,1" \
    --deduce "0:1,0;1:1,1" \
    --deduce-notes "乙抵赖 → 甲坦白更划算;乙坦白 → 甲坦白更划算" \
    --equilibrium "1,1" --equilibrium-label "纳什均衡" \
    --dur 12 --out matrix-qiutu.mp4
```

| 参数 | 说明 | 默认 |
|------|------|------|
| `--title` | 标题栏文字 | 必填 |
| `--rows` / `--cols` | 行/列标签，逗号分隔（行蓝签竖排、列灰签，推演时列签变橙） | 必填 |
| `--values` | 格值：行以 `\|` 分隔、格以 `;` 分隔、格内两行以 `/` 分隔（第一行蓝、第二行橙）；也可传 JSON 二维数组 | 必填 |
| `--highlight-order` | 逐格弹出顺序 `"行,列;行,列"`，按旁白叙述顺序排 | 行优先 |
| `--deduce` | 列推演步骤 `"列:关键格行,列;..."`，箭头指向关键格并呼吸高亮 | 每列指向均衡所在行 |
| `--deduce-notes` | 每步推演结论小字，分号分隔，与 `--deduce` 步数对应 | 无 |
| `--equilibrium` | 均衡格 `"行,列"`，橙框逐边描绘+对勾 | 无（无框选阶段） |
| `--equilibrium-label` | 均衡标签 | 纳什均衡 |
| `--mode` | `full`=弹出+推演+框选；`reveal`=只逐格弹出；`deduce`=格子常亮只演推演；`equilibrium`=只演框选。单镜只演一段时按镜选 mode，时长贴合该镜旁白 | full |
| `--dur` | 时长秒，各阶段按比例分配 | 10 |

## curve_anim.py 曲线图

```bash
# 复利（单曲线）
python3 curve_anim.py --title "复利：钱自己生钱" \
    --points "0,1;5,1.28;10,1.63;15,2.08;20,2.65;25,3.39;30,4.32" \
    --label "年化5%" --xlabel "年" --ylabel "万元" --unit "万" \
    --dur 6 --out curve-fuli.mp4

# 供需（双曲线 + 交点）
python3 curve_anim.py --title "供需决定价格" \
    --series '[{"label":"需求","color":"#FF8228","points":[[0,10],[10,2]]},
               {"label":"供给","color":"#1D78DB","points":[[0,2],[10,10]]}]' \
    --xlabel "数量" --ylabel "价格" --intersect --intersect-label "均衡点" \
    --dur 7 --out curve-gongxu.mp4
```

| 参数 | 说明 | 默认 |
|------|------|------|
| `--title` | 标题栏文字 | 必填 |
| `--points` | 单曲线数据点 `"x,y;x,y;..."`，逐点绘制（点越密曲线越平滑，复利类按公式采样） | 与 `--series` 二选一 |
| `--label` / `--color` | 单曲线标签 / 颜色 `#RRGGBB` | 无 / 阿蓝 |
| `--series` | 多曲线 JSON 数组 `[{label,color,points:[[x,y],...]}]`，逐条依次画出 | — |
| `--xlabel` / `--ylabel` | 轴标签 | 无 |
| `--unit` / `--decimals` | 终点气泡单位后缀 / 小数位 | 无 / 自动 |
| `--intersect` / `--intersect-label` | 标记前两条曲线交点（虚线垂落两轴+标签），供需均衡点用 | 关 / 均衡点 |
| `--no-end-label` | 不显示终点数值气泡 | 显示 |
| `--no-y-zero` | y 轴不从 0 起（默认从 0 起，不夸大涨幅） | 从 0 起 |
| `--dur` | 时长秒 | 6 |

## bar_anim.py 对比柱状图

```bash
python3 bar_anim.py --title "两种选择，差多少？" \
    --categories "都抵赖,都坦白" --values "1,3" --unit "年" \
    --colors "#1D78DB,#FF8228" --highlight 1 --highlight-label "3倍" \
    --dur 5 --out bar-duibi.mp4
```

| 参数 | 说明 | 默认 |
|------|------|------|
| `--title` | 标题栏文字 | 必填 |
| `--categories` / `--values` | 类目 / 数值，逗号分隔，数量须一致 | 必填 |
| `--colors` | 柱色 `#RRGGBB` 逗号分隔 | 蓝/橙/绿…轮换 |
| `--unit` / `--decimals` | 柱顶数字单位后缀 / 小数位 | 无 / 自动 |
| `--ylabel` | y 轴标签 | 无 |
| `--highlight` / `--highlight-label` | 高亮第几根柱（0 起，橙框描绘）/ 高亮标签 | 无 |
| `--dur` | 时长秒 | 5 |

y 轴默认从 0 起、不截断坐标轴，避免视觉夸大差距（严谨规范）。

## 依赖

Python 3 + Pillow + ffmpeg（系统已备）；字体 Noto Sans CJK（缺失时回退 Serif CJK）。
无外部图片/音频资产依赖，纯代码渲染。
