#!/usr/bin/env python3
"""对比柱状图动画模板（知识科普图表镜）。

画面：1080x1920，奶油底 + 深蓝墨标题栏 + 蓝/橙柱色（与阿蓝阿橙主色
#1D78DB / #FF8228 一致），图表区在画面上 2/3，下方留字幕安全区
（y>=1520 不放任何元素）。纯代码渲染，数字严禁 AI 生图。

动画：坐标轴/网格淡入 → 柱子逐根生长（ease-out）→ 柱顶数字同步滚动
到终值 → 可选高亮某一根（橙框描绘 + 标签，如「差了 3 倍」）。

用法：
  python3 bar_anim.py --title "两种选择，差多少？" \
      --categories "都抵赖,都坦白" --values "1,3" --unit "年" \
      --colors "#1D78DB,#FF8228" --highlight 1 --highlight-label "3倍" \
      --dur 5 --out bar-duibi.mp4

也可用 --config JSON 文件（字段同参数名；values 也可为
[{"label":..,"value":..,"color":..}, ...]）。输出带静音音轨，旁白另行混入。
数值须来自论断台账核源后的数字，与旁白逐字对齐；y 轴默认从 0 起，
不截断坐标轴夸大差距（严谨规范）。
"""
import argparse, json, math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
SAFE_TOP = 1520
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
if not os.path.exists(BOLD):
    BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
if not os.path.exists(REG):
    REG = BOLD

BG = (248, 246, 240)
INK = (35, 45, 65)
BLUE = (29, 120, 219)    # #1D78DB
ORANGE = (255, 130, 40)  # #FF8228
GREEN = (46, 170, 90)
GREY = (120, 130, 150)
GRID = (222, 218, 205)
PALETTE = [BLUE, ORANGE, GREEN, (150, 90, 200), (90, 170, 200), (220, 90, 110)]

PX0, PX1 = 190, 950
PY0, PY1 = 600, 1240   # PY1 为基线（x 轴）

def F(s, bold=True):
    return ImageFont.truetype(BOLD if bold else REG, max(10, int(s)))

def clamp(x):
    return max(0.0, min(1.0, x))

def ease(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3

def pop(x):
    x = clamp(x)
    return max(0.05, 1 + 2.2 * (x - 1) ** 3 + 1.2 * (x - 1) ** 2) if x < 1 else 1.0

def hex_col(s, default):
    if not s:
        return default
    s = s.lstrip("#")
    return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))

def fmt(v, decimals=None):
    if decimals is not None:
        return f"{v:.{decimals}f}"
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0").rstrip(".")

def nice_ticks(lo, hi, n=4):
    if hi <= lo:
        hi = lo + 1
    step0 = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(step0))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= step0)
    ticks, v = [], math.ceil(lo / step) * step
    while v <= hi + 1e-9:
        ticks.append(round(v, 10))
        v += step
    return ticks

class BarAnim:
    def __init__(self, cfg):
        self.title = cfg["title"]
        self.bars = cfg["bars"]  # [{label, value, color}]
        self.unit = cfg["unit"]
        self.ylabel = cfg["ylabel"]
        self.decimals = cfg["decimals"]
        self.highlight = cfg["highlight"]        # index 或 None
        self.highlight_label = cfg["highlight_label"]
        self.dur = cfg["dur"]
        vmax = max(b["value"] for b in self.bars)
        vmin = min(0.0, min(b["value"] for b in self.bars))
        self.ylo = vmin
        self.yhi = vmax + (vmax - vmin) * 0.18  # 柱顶数字留白
        d = self.dur
        self.t_axis = (0.0, 0.12 * d)
        self.t_grow = (0.12 * d, 0.80 * d)
        self.t_mark = (0.80 * d, 0.97 * d)

    def py(self, v):
        return PY1 - (v - self.ylo) / (self.yhi - self.ylo or 1) * (PY1 - PY0)

    def bar_geom(self, k):
        n = len(self.bars)
        slot = (PX1 - PX0) / n
        bw = min(240, slot * 0.58)
        cx = PX0 + slot * (k + 0.5)
        return cx - bw / 2, cx + bw / 2, cx

    def frame(self, t):
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([60, 140, W - 60, 300], 40, fill=INK)
        d.text((W / 2, 220), self.title,
               font=F(64 if len(self.title) <= 10 else 52),
               fill=(255, 255, 255), anchor="mm")

        axis_p = ease((t - self.t_axis[0]) / (self.t_axis[1] - self.t_axis[0]))
        a = int(255 * axis_p)
        for v in nice_ticks(self.ylo, self.yhi):
            y = self.py(v)
            if PY0 - 4 <= y <= PY1 + 4:
                d.line([PX0, y, PX1, y], fill=GRID + (a,), width=2)
                d.text((PX0 - 24, y), fmt(v), font=F(40, bold=False),
                       fill=GREY + (a,), anchor="rm")
        d.line([PX0, PY1, PX1 + 10, PY1], fill=INK + (a,), width=5)
        if self.ylabel:
            d.text((PX0 - 10, PY0 - 70), self.ylabel, font=F(46),
                   fill=INK + (a,), anchor="mm")

        n = len(self.bars)
        span = (self.t_grow[1] - self.t_grow[0]) / n
        base_y = self.py(0.0)
        for k, b in enumerate(self.bars):
            x0, x1, cx = self.bar_geom(k)
            start = self.t_grow[0] + k * span
            prog = ease((t - start) / (span * 1.15))  # 略有重叠，逐根生长
            cur = b["value"] * prog
            top_y = self.py(cur)
            if prog > 0:
                # 柱体（圆角顶）
                d.rounded_rectangle([x0, top_y, x1, base_y], 22,
                                    fill=b["color"] + (255,))
                d.rectangle([x0, base_y - 22, x1, base_y], fill=b["color"] + (255,))
                # 柱顶数字滚动（与生长同步，终值停稳）
                num = fmt(cur, self.decimals) + self.unit
                d.text((cx, top_y - 56), num, font=F(62), fill=b["color"],
                       anchor="mm")
            # 类目标签（轴下方淡入；长标签自动缩小字号）
            lab = b["label"]
            fs = 50 if len(lab) <= 5 else (42 if len(lab) <= 7 else 36)
            d.text((cx, PY1 + 64), lab, font=F(fs), fill=INK + (a,), anchor="mm")

        # 高亮框 + 标签
        mark_p = clamp((t - self.t_mark[0]) / (self.t_mark[1] - self.t_mark[0]))
        if self.highlight is not None and mark_p > 0:
            k = self.highlight
            x0, x1, cx = self.bar_geom(k)
            top_y = self.py(self.bars[k]["value"])
            pad = 26
            # 边框逐边描绘
            bx0, by0, bx1, by1 = x0 - pad, top_y - 128, x1 + pad, PY1 + 26
            per = 2 * ((bx1 - bx0) + (by1 - by0))
            target = per * clamp(mark_p / 0.55)
            r = 30
            pts = [(bx0 + r, by0), (bx1 - r, by0), (bx1, by0 + r), (bx1, by1 - r),
                   (bx1 - r, by1), (bx0 + r, by1), (bx0, by1 - r), (bx0, by0 + r),
                   (bx0 + r, by0)]
            acc = 0
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                seg = math.hypot(bx - ax, by - ay)
                if acc + seg <= target:
                    d.line([ax, ay, bx, by], fill=ORANGE, width=10)
                    acc += seg
                else:
                    f = (target - acc) / seg if seg else 0
                    d.line([ax, ay, ax + (bx - ax) * f, ay + (by - ay) * f],
                           fill=ORANGE, width=10)
                    break
            if self.highlight_label:
                lp = pop(clamp((mark_p - 0.5) / 0.35))
                if lp > 0:
                    f = F(54)
                    tw = d.textlength(self.highlight_label, font=f)
                    bw, bh = (tw + 72) * lp, 98 * lp
                    bx = min(max(cx, 60 + bw / 2), W - 60 - bw / 2)
                    by = max(by0 - 84, 360)
                    d.rounded_rectangle([bx - bw / 2, by - bh / 2,
                                         bx + bw / 2, by + bh / 2],
                                        int(28 * lp), fill=ORANGE + (245,))
                    if mark_p > 0.72:
                        d.text((bx, by), self.highlight_label, font=f,
                               fill=(255, 255, 255), anchor="mm")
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
        print(f"bar done: {out} title={self.title} dur={self.dur}s bars={len(self.bars)}")

def build_cfg(a):
    cfg = {}
    if a.config:
        with open(a.config, encoding="utf-8") as fh:
            cfg = json.load(fh)
    def pick(name, cli):
        return cli if cli is not None else cfg.get(name)
    title = pick("title", a.title)
    if not title:
        sys.exit("缺少 --title（或在 --config JSON 中提供）")
    bars = []
    values_raw = pick("values", a.values)
    if isinstance(values_raw, list) and values_raw and isinstance(values_raw[0], dict):
        for k, v in enumerate(values_raw):
            bars.append({"label": v.get("label", ""),
                         "value": float(v["value"]),
                         "color": hex_col(v.get("color"),
                                          PALETTE[k % len(PALETTE)])})
    else:
        cats_raw = pick("categories", a.categories)
        if cats_raw is None or values_raw is None:
            sys.exit("缺少 --categories/--values（或在 --config JSON 中提供）")
        cats = cats_raw.split(",") if isinstance(cats_raw, str) else cats_raw
        vals = [float(x) for x in values_raw.split(",")] \
            if isinstance(values_raw, str) else [float(x) for x in values_raw]
        if len(cats) != len(vals):
            sys.exit(f"--categories({len(cats)}) 与 --values({len(vals)}) 数量不符")
        colors_raw = pick("colors", a.colors)
        colors = colors_raw.split(",") if isinstance(colors_raw, str) else colors_raw
        for k, (c, v) in enumerate(zip(cats, vals)):
            col = hex_col(colors[k].strip(), PALETTE[k % len(PALETTE)]) \
                if colors and k < len(colors) else PALETTE[k % len(PALETTE)]
            bars.append({"label": str(c).strip(), "value": v, "color": col})
    if not bars:
        sys.exit("至少需要一根柱子")
    hl = pick("highlight", a.highlight)
    if hl is not None and not (0 <= int(hl) < len(bars)):
        sys.exit(f"--highlight {hl} 超出柱子范围 0..{len(bars) - 1}")
    return {
        "title": title, "bars": bars,
        "unit": pick("unit", a.unit) or "",
        "ylabel": pick("ylabel", a.ylabel) or "",
        "decimals": pick("decimals", a.decimals),
        "highlight": int(hl) if hl is not None else None,
        "highlight_label": pick("highlight_label", a.highlight_label) or "",
        "dur": pick("dur", a.dur) or 5.0,
    }

if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="对比柱状图动画（逐根生长+数字滚动，可选高亮框）")
    ap.add_argument("--title", help='标题，如 "两种选择，差多少？"')
    ap.add_argument("--categories", help='类目，逗号分隔，如 "都抵赖,都坦白"')
    ap.add_argument("--values", help='数值，逗号分隔，如 "1,3"')
    ap.add_argument("--colors", help='柱色 #RRGGBB 逗号分隔（默认蓝/橙/绿…轮换）')
    ap.add_argument("--unit", help='柱顶数字单位后缀，如 "年" / "万"')
    ap.add_argument("--ylabel", help='y 轴标签，如 "刑期（年）"')
    ap.add_argument("--decimals", type=int, help="数字小数位（默认自动去尾零）")
    ap.add_argument("--highlight", type=int, help="高亮第几根柱（0 起），橙框描绘")
    ap.add_argument("--highlight-label", dest="highlight_label",
                    help='高亮标签，如 "3倍"')
    ap.add_argument("--dur", type=float, help="时长秒（默认 5）")
    ap.add_argument("--fps", type=int, default=30, help="帧率（默认 30）")
    ap.add_argument("--config", help="JSON 配置文件（字段同参数名，CLI 参数优先）")
    ap.add_argument("--out", required=True, help="输出 mp4 路径")
    a = ap.parse_args()
    BarAnim(build_cfg(a)).render(a.out, a.fps)
