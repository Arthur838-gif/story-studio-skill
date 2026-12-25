#!/usr/bin/env python3
"""收益矩阵动画模板（知识科普图表镜）。

从样片《囚徒困境》anim/render_anim.py 的矩阵三镜（逐格弹出 s2 / 列推演
deduce / 均衡框选 s6）与 edit/make_matrix.py 抽象而来，参数化后可复用到
智猪博弈、斗鸡博弈、价格战等一切 2x2（或 NxM）收益矩阵选题。

画面：1080x1920，奶油底 + 深蓝墨标题栏 + 蓝/橙行列色（与阿蓝阿橙主色
#1D78DB / #FF8228 一致），图表区在画面上 2/3，下方留字幕安全区
（y>=1520 不放任何元素）。纯代码渲染，数字严禁 AI 生图。

动画阶段（--mode full 时按时长比例自动分配）：
  1. 逐格弹出：按 --highlight-order 的顺序逐格 overshoot 弹出
  2. 列推演：逐列列头变橙 + 整列罩色，绿色箭头滑入指向该列关键格，
     关键格呼吸高亮，下方出现推演结论小字
  3. 均衡框选：均衡格橙框逐边描绘 + 对勾弹出 + 标签弹出
单镜只演一段时用 --mode reveal / deduce / equilibrium，其余格子直接常亮，
方便动画时点对齐该镜旁白（说到哪格亮哪格）。

用法（囚徒困境）：
  python3 matrix_anim.py --title "囚徒困境 · 刑期表" \
      --rows "甲抵赖,甲坦白" --cols "乙抵赖,乙坦白" \
      --values "甲 1年/乙 1年;甲 4年/乙 释放|甲 释放/乙 4年;甲 3年/乙 3年" \
      --highlight-order "0,0;1,1;1,0;0,1" \
      --deduce "0:1,0;1:1,1" \
      --deduce-notes "乙抵赖 → 甲坦白更划算;乙坦白 → 甲坦白更划算" \
      --equilibrium "1,1" --equilibrium-label "纳什均衡" \
      --dur 12 --out matrix-qiutu.mp4

也可用 JSON 配置文件（字段同参数名，values 为二维数组、每格为字符串列表）：
  python3 matrix_anim.py --config matrix.json --out matrix.mp4

输出为带静音音轨的 mp4（方便与旁白轨 acrossfade 拼接），旁白另行混入。
"""
import argparse, json, math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
SAFE_TOP = 1520  # 字幕安全区起点：此线以下不放元素
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
if not os.path.exists(BOLD):
    BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
if not os.path.exists(REG):
    REG = BOLD

BG = (248, 246, 240)       # 奶油底
INK = (35, 45, 65)         # 深蓝墨
BLUE = (29, 120, 219)      # #1D78DB 阿蓝主色（行 / 第一行数值）
ORANGE = (255, 130, 40)    # #FF8228 阿橙主色（列高亮 / 第二行数值 / 均衡）
GREEN = (46, 170, 90)      # 推演关键格
GREY = (120, 130, 150)
CELL = (255, 255, 255)
EQ_FILL = (255, 232, 200)

def F(s):
    return ImageFont.truetype(BOLD, max(10, int(s)))

def clamp(x):
    return max(0.0, min(1.0, x))

def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3

def pop(x):
    """overshoot 弹出，与样片 render_anim.py 同款。"""
    x = clamp(x)
    return max(0.05, 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2) if x < 1 else 1.0

def lerp_col(a, b, t):
    return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))

class MatrixAnim:
    def __init__(self, cfg):
        self.title = cfg["title"]
        self.rows = cfg["rows"]
        self.cols = cfg["cols"]
        self.values = cfg["values"]          # values[i][j] = [line1, line2, ...]
        self.order = cfg["highlight_order"]  # [(i, j), ...] 弹出顺序
        self.deduce = cfg["deduce"]          # [(col_j, (i, j), note), ...]
        self.eq = cfg["equilibrium"]         # (i, j) 或 None
        self.eq_label = cfg["equilibrium_label"]
        self.mode = cfg["mode"]
        self.dur = cfg["dur"]
        self.nr, self.nc = len(self.rows), len(self.cols)
        # 网格几何：左侧留行标签栏，整体落在字幕安全区之上
        self.gx, self.gy = 170, 470
        self.cw = min(380, (W - 70 - self.gx) // self.nc)
        self.ch = min(300, (1180 - self.gy) // self.nr)
        self.grid_w = self.cw * self.nc
        self.grid_h = self.ch * self.nr
        # ---- 阶段时间轴（秒）----
        d = self.dur
        if self.mode == "reveal":
            self.t_pop, self.t_deduce, self.t_eq = (0.05 * d, 0.75 * d), None, None
        elif self.mode == "deduce":
            self.t_pop, self.t_deduce, self.t_eq = None, (0.05 * d, 0.92 * d), None
        elif self.mode == "equilibrium":
            self.t_pop, self.t_deduce, self.t_eq = None, None, (0.08 * d, 0.85 * d)
        else:  # full
            self.t_pop = (0.04 * d, 0.34 * d)
            self.t_deduce = (0.38 * d, 0.74 * d) if self.deduce else None
            self.t_eq = (0.78 * d, 0.97 * d) if self.eq else None

    # ---------- 基础绘制 ----------
    def base(self, hl_col=None, hl_prog=0.0):
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([60, 140, W - 60, 300], 40, fill=INK)
        fs = 64 if len(self.title) <= 10 else 52
        d.text((W / 2, 220), self.title, font=F(fs), fill=(255, 255, 255), anchor="mm")
        # 列头（推演时变橙 + 整列罩色）
        for j, label in enumerate(self.cols):
            x = self.gx + j * self.cw
            col = GREY
            if hl_col == j and hl_prog > 0:
                col = lerp_col(GREY, ORANGE, ease(hl_prog))
            d.rounded_rectangle([x + 8, self.gy - 110, x + self.cw - 8, self.gy - 16],
                                24, fill=col)
            d.text((x + self.cw / 2, self.gy - 63), label,
                   font=F(52 if len(label) <= 4 else 42),
                   fill=(255, 255, 255), anchor="mm")
            if hl_col == j and hl_prog > 0:
                d.rounded_rectangle(
                    [x + 8, self.gy + 8, x + self.cw - 8, self.gy + self.grid_h - 8],
                    28, fill=BLUE + (int(36 * ease(hl_prog)),))
        # 行头（竖排蓝签）
        for i, label in enumerate(self.rows):
            y = self.gy + i * self.ch
            d.rounded_rectangle([36, y + 8, self.gx - 14, y + self.ch - 8], 24, fill=BLUE)
            fs = 50 if len(label) <= 4 else 40
            step = fs + 8
            for k, c in enumerate(label):
                d.text(((36 + self.gx - 14) / 2,
                        y + self.ch / 2 + (k - (len(label) - 1) / 2) * step),
                       c, font=F(fs), fill=(255, 255, 255), anchor="mm")
        return im

    def cell_tile(self, i, j, fill=CELL, outline=None, ow=10):
        tile = Image.new("RGBA", (self.cw, self.ch), (0, 0, 0, 0))
        d = ImageDraw.Draw(tile)
        d.rounded_rectangle([8, 8, self.cw - 8, self.ch - 8], 28,
                            fill=fill + (255,), outline=(200, 205, 215), width=3)
        lines = self.values[i][j]
        fs = 58 if self.cw >= 340 else 46
        if max(len(s) for s in lines) > 6:
            fs = int(fs * 0.8)
        gap = fs + 46
        y0 = self.ch / 2 - gap * (len(lines) - 1) / 2
        for k, line in enumerate(lines):
            col = BLUE if k == 0 else ORANGE if k == 1 else INK
            d.text((self.cw / 2, y0 + k * gap), line, font=F(fs), fill=col, anchor="mm")
        if outline:
            d.rounded_rectangle([8, 8, self.cw - 8, self.ch - 8], 28,
                                outline=outline + (255,), width=ow)
        return tile

    def paste_cell(self, im, i, j, prog, fill=CELL, outline=None):
        if prog <= 0:
            return
        s = pop(prog)
        tile = self.cell_tile(i, j, fill, outline)
        nw, nh = max(2, int(self.cw * s)), max(2, int(self.ch * s))
        tile = tile.resize((nw, nh), Image.BILINEAR)
        if prog < 1:
            a = tile.split()[3].point(lambda v: int(v * clamp(prog * 1.4)))
            tile.putalpha(a)
        im.paste(tile, (self.gx + j * self.cw + (self.cw - nw) // 2,
                        self.gy + i * self.ch + (self.ch - nh) // 2), tile)

    def arrow(self, im, cx, cy, prog, color=GREEN):
        """绿色下箭头从上方滑入，箭尖落在 cy。"""
        if prog <= 0:
            return
        tip = cy - (1 - ease(prog)) * 260
        d = ImageDraw.Draw(im, "RGBA")
        a = int(255 * clamp(prog * 1.5))
        d.polygon([(cx - 26, tip - 150), (cx + 26, tip - 150), (cx + 26, tip - 58),
                   (cx + 62, tip - 58), (cx, tip), (cx - 62, tip - 58),
                   (cx - 26, tip - 58)], fill=color + (a,))

    def note_tag(self, im, text, prog):
        if prog <= 0 or not text:
            return
        y = self.gy + self.grid_h + 95 + (1 - ease(prog)) * 90
        d = ImageDraw.Draw(im, "RGBA")
        d.text((W / 2, y), text, font=F(54), fill=GREEN + (int(255 * prog),), anchor="mm")

    def frame_draw_on(self, im, x0, y0, x1, y1, prog, color=ORANGE, width=12, r=28):
        """圆角框沿周长逐边描绘。"""
        if prog <= 0:
            return
        per = 2 * ((x1 - x0) + (y1 - y0))
        target = per * clamp(prog)
        d = ImageDraw.Draw(im, "RGBA")
        pts = [(x0 + r, y0), (x1 - r, y0), (x1, y0 + r), (x1, y1 - r),
               (x1 - r, y1), (x0 + r, y1), (x0, y1 - r), (x0, y0 + r), (x0 + r, y0)]
        acc = 0
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            seg = math.hypot(bx - ax, by - ay)
            if acc + seg <= target:
                d.line([ax, ay, bx, by], fill=color, width=width)
                acc += seg
            else:
                f = (target - acc) / seg if seg else 0
                d.line([ax, ay, ax + (bx - ax) * f, ay + (by - ay) * f],
                       fill=color, width=width)
                break

    def check_pop(self, im, cx, cy, prog):
        if prog <= 0:
            return
        s = pop(prog)
        d = ImageDraw.Draw(im, "RGBA")
        r = 64 * s
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GREEN)
        d.line([cx - 34 * s, cy + 2 * s, cx - 10 * s, cy + 28 * s,
                cx + 38 * s, cy - 30 * s], fill=(255, 255, 255),
               width=max(2, int(16 * s)), joint="curve")

    def label_tag(self, im, text, cy, prog, fill=ORANGE, fs=60):
        if prog <= 0 or not text:
            return
        s = pop(prog)
        d = ImageDraw.Draw(im, "RGBA")
        f = F(fs)
        tw = d.textlength(text, font=f)
        bw, bh = (tw + 96) * s, (fs + 52) * s
        d.rounded_rectangle([W / 2 - bw / 2, cy - bh / 2, W / 2 + bw / 2, cy + bh / 2],
                            int(30 * s), fill=fill + (240,))
        if prog > 0.55:
            d.text((W / 2, cy), text, font=f, fill=(255, 255, 255), anchor="mm")

    # ---------- 帧合成 ----------
    def frame(self, t):
        # 当前推演步
        ded = None
        if self.t_deduce and t >= self.t_deduce[0]:
            a, b = self.t_deduce
            # full 模式推演结束后退场，让位均衡框选；deduce 模式保持末步到结尾
            if t < b or self.mode == "deduce":
                span = (b - a) / max(1, len(self.deduce))
                k = min(len(self.deduce) - 1, int((t - a) / span))
                ded = (k, min(1.0, (t - a - k * span) / span))  # (步号, 步内进度)
        hl_col = self.deduce[ded[0]][0] if ded else None
        hl_prog = clamp(ded[1] / 0.18) if ded else 0.0
        im = self.base(hl_col, hl_prog)

        # 均衡阶段进度
        eq_p = 0.0
        if self.t_eq and t >= self.t_eq[0]:
            eq_p = clamp((t - self.t_eq[0]) / (self.t_eq[1] - self.t_eq[0]))

        for i in range(self.nr):
            for j in range(self.nc):
                # 弹出进度
                if self.t_pop:
                    a, b = self.t_pop
                    idx = self.order.index((i, j)) if (i, j) in self.order else len(self.order)
                    start = a + (b - a) * idx / max(1, len(self.order))
                    prog = clamp((t - start) / 0.5)
                else:
                    prog = 1.0
                fill, outline = CELL, None
                if ded and (i, j) == self.deduce[ded[0]][1]:
                    pulse = 0.5 + 0.5 * math.sin(t * 4.2)  # 呼吸高亮
                    fill = lerp_col(CELL, (190, 238, 205), pulse)
                    outline = GREEN
                if self.eq and (i, j) == self.eq and eq_p > 0:
                    fill = EQ_FILL
                self.paste_cell(im, i, j, prog, fill=fill, outline=outline)

        # 推演箭头 + 结论小字
        if ded:
            _, (ci, cj), note = self.deduce[ded[0]]
            cx = self.gx + cj * self.cw + self.cw / 2
            cy = self.gy + ci * self.ch
            self.arrow(im, cx, cy - 6, clamp((ded[1] - 0.15) / 0.25))
            self.note_tag(im, note, clamp((ded[1] - 0.55) / 0.2))

        # 均衡框选 + 对勾 + 标签
        if self.eq and eq_p > 0:
            i, j = self.eq
            x0, y0 = self.gx + j * self.cw + 8, self.gy + i * self.ch + 8
            x1, y1 = self.gx + (j + 1) * self.cw - 8, self.gy + (i + 1) * self.ch - 8
            self.frame_draw_on(im, x0, y0, x1, y1, clamp(eq_p / 0.55))
            self.check_pop(im, x1 - 10, y0 + 10, clamp((eq_p - 0.55) / 0.2))
            self.label_tag(im, self.eq_label, self.gy + self.grid_h + 105,
                           clamp((eq_p - 0.72) / 0.2))
        return im

    def render(self, out, fps=30):
        cmd = ["ffmpeg", "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(fps), "-i", "-",
               "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
               "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "64k",
               "-t", str(self.dur), "-movflags", "+faststart", out]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for n in range(int(fps * self.dur)):
            proc.stdin.write(self.frame(n / fps).tobytes())
        proc.stdin.close()
        proc.wait()
        if proc.returncode != 0:
            sys.exit(f"ffmpeg failed: {proc.returncode}")
        print(f"matrix done: {out} title={self.title} dur={self.dur}s mode={self.mode}")

# ---------- 参数解析 ----------
def parse_values(s, nr, nc):
    """'甲 1年/乙 1年;甲 4年/乙 释放|甲 释放/乙 4年;甲 3年/乙 3年'
    行以 | 分隔、格以 ; 分隔、格内行以 / 分隔；或直接传 JSON 二维数组。"""
    if s.strip().startswith("["):
        raw = json.loads(s)
        return [[[str(x) for x in (cell if isinstance(cell, list) else [cell])]
                 for cell in row] for row in raw]
    rows = []
    for row_s in s.split("|"):
        rows.append([[ln.strip() for ln in cell.split("/")]
                     for cell in row_s.split(";")])
    if len(rows) != nr or any(len(r) != nc for r in rows):
        sys.exit(f"--values 形状与 --rows/--cols 不符：期望 {nr}x{nc}，"
                 f"得到 {[len(r) for r in rows]}")
    return rows

def parse_pairs(s):
    """'0,0;1,1' -> [(0,0),(1,1)]"""
    if not s:
        return []
    return [tuple(int(x) for x in p.split(",")) for p in s.split(";") if p.strip()]

def build_cfg(a):
    cfg = {}
    if a.config:
        with open(a.config, encoding="utf-8") as fh:
            cfg = json.load(fh)
    def pick(name, cli):
        return cli if cli is not None else cfg.get(name)
    title = pick("title", a.title)
    rows = pick("rows", a.rows.split(",") if a.rows else None)
    cols = pick("cols", a.cols.split(",") if a.cols else None)
    if not (title and rows and cols):
        sys.exit("缺少 --title/--rows/--cols（或在 --config JSON 中提供）")
    values_raw = pick("values", a.values)
    if values_raw is None:
        sys.exit("缺少 --values（或在 --config JSON 中提供）")
    if isinstance(values_raw, str):
        values = parse_values(values_raw, len(rows), len(cols))
    else:
        values = [[[str(x) for x in (cell if isinstance(cell, list) else [cell])]
                   for cell in row] for row in values_raw]
    order_raw = pick("highlight_order", a.highlight_order)
    if isinstance(order_raw, str):
        order = parse_pairs(order_raw)
    elif order_raw:
        order = [tuple(p) for p in order_raw]
    else:  # 默认行优先
        order = [(i, j) for i in range(len(rows)) for j in range(len(cols))]
    eq_raw = pick("equilibrium", a.equilibrium)
    eq = tuple(int(x) for x in eq_raw.split(",")) if isinstance(eq_raw, str) \
        else (tuple(eq_raw) if eq_raw else None)
    # 推演步骤：--deduce "列:行,列;..."，缺省为每列指向均衡行（无均衡则末行）
    notes = a.deduce_notes.split(";") if a.deduce_notes else cfg.get("deduce_notes", [])
    deduce = []
    ded_raw = pick("deduce", a.deduce)
    if isinstance(ded_raw, str) and ded_raw:
        for k, part in enumerate(ded_raw.split(";")):
            col_s, cell_s = part.split(":")
            cell = tuple(int(x) for x in cell_s.split(","))
            deduce.append((int(col_s), cell, notes[k] if k < len(notes) else ""))
    elif ded_raw:
        for k, step in enumerate(ded_raw):
            deduce.append((step["col"], tuple(step["cell"]),
                           step.get("note", notes[k] if k < len(notes) else "")))
    else:
        best_row = eq[0] if eq else len(rows) - 1
        for j in range(len(cols)):
            deduce.append((j, (best_row, j), notes[j] if j < len(notes) else ""))
    return {
        "title": title, "rows": [r.strip() for r in rows],
        "cols": [c.strip() for c in cols], "values": values,
        "highlight_order": order, "deduce": deduce, "equilibrium": eq,
        "equilibrium_label": pick("equilibrium_label", a.equilibrium_label) or "纳什均衡",
        "mode": pick("mode", a.mode) or "full",
        "dur": pick("dur", a.dur) or 10.0,
    }

if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="收益矩阵动画（逐格弹出→列推演箭头呼吸高亮→均衡框选）")
    ap.add_argument("--title", help='标题，如 "囚徒困境 · 刑期表"')
    ap.add_argument("--rows", help='行标签，逗号分隔，如 "甲抵赖,甲坦白"')
    ap.add_argument("--cols", help='列标签，逗号分隔，如 "乙抵赖,乙坦白"')
    ap.add_argument("--values",
                    help='格值：行以 | 分隔、格以 ; 分隔、格内两行以 / 分隔，'
                         '如 "甲 1年/乙 1年;甲 4年/乙 释放|甲 释放/乙 4年;甲 3年/乙 3年"；'
                         '也可传 JSON 二维数组')
    ap.add_argument("--highlight-order", dest="highlight_order",
                    help='逐格弹出顺序 "行,列;行,列"，如 "0,0;1,1;1,0;0,1"（默认行优先）')
    ap.add_argument("--deduce",
                    help='列推演步骤 "列:行,列;..."，如 "0:1,0;1:1,1"'
                         '（默认每列指向均衡所在行）')
    ap.add_argument("--deduce-notes", dest="deduce_notes",
                    help='每步推演结论小字，分号分隔，如 "乙抵赖 → 甲坦白更划算;乙坦白 → 甲坦白更划算"')
    ap.add_argument("--equilibrium", help='均衡格 "行,列"，如 "1,1"（不传则无框选阶段）')
    ap.add_argument("--equilibrium-label", dest="equilibrium_label",
                    help="均衡标签（默认 纳什均衡）")
    ap.add_argument("--mode", choices=["full", "reveal", "deduce", "equilibrium"],
                    help="full=弹出+推演+框选全程；reveal=只逐格弹出；"
                         "deduce=格子常亮只演列推演；equilibrium=只演框选（默认 full）")
    ap.add_argument("--dur", type=float, help="时长秒（默认 10）")
    ap.add_argument("--fps", type=int, default=30, help="帧率（默认 30）")
    ap.add_argument("--config", help="JSON 配置文件（字段同参数名，CLI 参数优先）")
    ap.add_argument("--out", required=True, help="输出 mp4 路径")
    a = ap.parse_args()
    MatrixAnim(build_cfg(a)).render(a.out, a.fps)
