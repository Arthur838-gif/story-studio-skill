#!/usr/bin/env python3
"""曲线图动画模板（知识科普图表镜）：复利曲线 / 供需曲线。

画面：1080x1920，奶油底 + 深蓝墨标题栏 + 蓝/橙曲线（与阿蓝阿橙主色
#1D78DB / #FF8228 一致），坐标区在画面上 2/3，下方留字幕安全区
（y>=1520 不放任何元素）。纯代码渲染，数字严禁 AI 生图。

动画：坐标轴与网格淡入 → 每条曲线逐点一笔笔画出（笔尖圆点跟随，
曲线下方淡色填充）→ 终点标注弹出（数值气泡）；双曲线时可选交点
标记（供需均衡点：虚线垂落两轴 + 标签）。

用法（复利，单曲线）：
  python3 curve_anim.py --title "复利：钱自己生钱" \
      --points "0,1;5,1.28;10,1.63;15,2.08;20,2.65;25,3.39;30,4.32" \
      --label "年化5%" --xlabel "年" --ylabel "万元" --unit "万" \
      --dur 6 --out curve-fuli.mp4

用法（供需，双曲线 + 交点）：--series 传 JSON：
  python3 curve_anim.py --title "供需决定价格" \
      --series '[{"label":"需求","color":"#FF8228","points":[[0,10],[10,2]]},
                 {"label":"供给","color":"#1D78DB","points":[[0,2],[10,10]]}]' \
      --xlabel "数量" --ylabel "价格" --intersect --intersect-label "均衡点" \
      --dur 7 --out curve-gongxu.mp4

也可用 --config JSON 文件（字段同参数名）。输出带静音音轨，旁白另行混入。
数据点须来自论断台账核源后的数字，终点标注与旁白逐字对齐。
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
PALETTE = [BLUE, ORANGE, GREEN, (150, 90, 200)]

# 坐标区（字幕安全区之上）
PX0, PX1 = 190, 950    # 绘图区左右
PY0, PY1 = 560, 1260   # 绘图区上下（PY1 为 x 轴）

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

def nice_ticks(lo, hi, n=5):
    """生成约 n 个整齐刻度。"""
    if hi <= lo:
        hi = lo + 1
    step0 = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(step0))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= step0)
    start = math.ceil(lo / step) * step
    ticks, v = [], start
    while v <= hi + 1e-9:
        ticks.append(round(v, 10))
        v += step
    return ticks

class CurveAnim:
    def __init__(self, cfg):
        self.title = cfg["title"]
        self.series = cfg["series"]  # [{label, color, points:[(x,y)..]}]
        self.xlabel, self.ylabel = cfg["xlabel"], cfg["ylabel"]
        self.unit = cfg["unit"]
        self.decimals = cfg["decimals"]
        self.intersect = cfg["intersect"]
        self.intersect_label = cfg["intersect_label"]
        self.end_label = cfg["end_label"]  # True 时终点数值气泡
        self.dur = cfg["dur"]
        xs = [p[0] for s in self.series for p in s["points"]]
        ys = [p[1] for s in self.series for p in s["points"]]
        self.xlo, self.xhi = min(xs), max(xs)
        self.ylo = min(0.0, min(ys)) if cfg["y_zero"] else min(ys)
        self.yhi = max(ys)
        pad = (self.yhi - self.ylo) * 0.12 or 1
        self.yhi += pad
        if not cfg["y_zero"]:
            self.ylo -= pad
        # 时间轴：轴淡入 0-12%，曲线依次画 12%-78%，标注/交点 78%-100%
        d = self.dur
        self.t_axis = (0.0, 0.12 * d)
        self.t_draw = (0.12 * d, 0.78 * d)
        self.t_mark = (0.78 * d, 0.97 * d)

    def px(self, x):
        return PX0 + (x - self.xlo) / (self.xhi - self.xlo or 1) * (PX1 - PX0)

    def py(self, y):
        return PY1 - (y - self.ylo) / (self.yhi - self.ylo or 1) * (PY1 - PY0)

    def partial_points(self, points, prog):
        """按折线弧长进度截取已画出的点列（含插值笔尖）。"""
        pts = [(self.px(x), self.py(y)) for x, y in points]
        if prog >= 1:
            return pts
        segs = [math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1])
                for i in range(len(pts) - 1)]
        target = sum(segs) * clamp(prog)
        out, acc = [pts[0]], 0.0
        for i, seg in enumerate(segs):
            if acc + seg <= target:
                out.append(pts[i + 1])
                acc += seg
            else:
                f = (target - acc) / seg if seg else 0
                out.append((pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f,
                            pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f))
                break
        return out

    def find_intersect(self):
        """前两条曲线折线的第一个交点（数据坐标），无则 None。"""
        if len(self.series) < 2:
            return None
        a, b = self.series[0]["points"], self.series[1]["points"]
        for i in range(len(a) - 1):
            for j in range(len(b) - 1):
                (x1, y1), (x2, y2) = a[i], a[i + 1]
                (x3, y3), (x4, y4) = b[j], b[j + 1]
                den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
                if abs(den) < 1e-12:
                    continue
                t = ((x1 - x3) * (y3 - y4) - (y1 - y3) * (x3 - x4)) / den
                u = -((x1 - x2) * (y1 - y3) - (y1 - y2) * (x1 - x3)) / den
                if 0 <= t <= 1 and 0 <= u <= 1:
                    return (x1 + t * (x2 - x1), y1 + t * (y2 - y1))
        return None

    def frame(self, t):
        im = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(im, "RGBA")
        d.rounded_rectangle([60, 140, W - 60, 300], 40, fill=INK)
        d.text((W / 2, 220), self.title,
               font=F(64 if len(self.title) <= 10 else 52),
               fill=(255, 255, 255), anchor="mm")

        axis_p = ease((t - self.t_axis[0]) / (self.t_axis[1] - self.t_axis[0]))
        a = int(255 * axis_p)
        # 网格 + y 刻度
        for v in nice_ticks(self.ylo, self.yhi):
            y = self.py(v)
            if PY0 - 4 <= y <= PY1 + 4:
                d.line([PX0, y, PX1, y], fill=GRID + (a,), width=2)
                d.text((PX0 - 24, y), fmt(v), font=F(40, bold=False),
                       fill=GREY + (a,), anchor="rm")
        # x 刻度
        for v in nice_ticks(self.xlo, self.xhi):
            x = self.px(v)
            if PX0 - 4 <= x <= PX1 + 4:
                d.line([x, PY1, x, PY1 + 14], fill=GREY + (a,), width=3)
                d.text((x, PY1 + 52), fmt(v), font=F(40, bold=False),
                       fill=GREY + (a,), anchor="mm")
        # 轴线 + 箭头
        d.line([PX0, PY1, PX1 + 26, PY1], fill=INK + (a,), width=5)
        d.polygon([(PX1 + 26, PY1), (PX1 + 2, PY1 - 13), (PX1 + 2, PY1 + 13)],
                  fill=INK + (a,))
        d.line([PX0, PY1, PX0, PY0 - 26], fill=INK + (a,), width=5)
        d.polygon([(PX0, PY0 - 26), (PX0 - 13, PY0 - 2), (PX0 + 13, PY0 - 2)],
                  fill=INK + (a,))
        if self.ylabel:
            d.text((PX0 - 10, PY0 - 78), self.ylabel, font=F(46),
                   fill=INK + (a,), anchor="mm")
        if self.xlabel:
            d.text(((PX0 + PX1) / 2, PY1 + 128), self.xlabel, font=F(46),
                   fill=INK + (a,), anchor="mm")

        # 曲线逐条绘制
        n = len(self.series)
        span = (self.t_draw[1] - self.t_draw[0]) / n
        for k, s in enumerate(self.series):
            start = self.t_draw[0] + k * span
            prog = clamp((t - start) / (span * 0.92))
            if prog <= 0:
                continue
            col = s["color"]
            pts = self.partial_points(s["points"], ease(prog) if prog < 1 else 1)
            if len(pts) >= 2:
                # 曲线下淡色填充（单曲线或第一条时更明显）
                fill_pts = pts + [(pts[-1][0], PY1), (pts[0][0], PY1)]
                d.polygon(fill_pts, fill=col + (34 if n == 1 else 20,))
                d.line(pts, fill=col, width=10, joint="curve")
            # 笔尖 / 终点圆点
            hx, hy = pts[-1]
            r = 17 if prog < 1 else 15
            d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=(255, 255, 255),
                      outline=col, width=7)
            # 曲线标签：跟随笔尖，画完停在终点旁（上升线标上方、下降线标下方避开线体）
            if s["label"]:
                rising = s["points"][-1][1] >= s["points"][0][1]
                ly = hy - 52 if rising else hy + 56
                if hx < PX1 - 190:
                    d.text((hx + 30, ly), s["label"], font=F(48), fill=col, anchor="lm")
                else:
                    d.text((hx - 30, ly), s["label"], font=F(48), fill=col, anchor="rm")

        # 终点标注气泡（最后一条画完后弹出；多曲线时每条终点都标）
        mark_p = clamp((t - self.t_mark[0]) / (self.t_mark[1] - self.t_mark[0]))
        if self.end_label and mark_p > 0:
            for s in self.series:
                ex, ey = s["points"][-1]
                cx, cy = self.px(ex), self.py(ey)
                text = fmt(ey, self.decimals) + self.unit
                sc = pop(clamp(mark_p / 0.45))
                f = F(56)
                tw = d.textlength(text, font=f)
                bw, bh = (tw + 64) * sc, 96 * sc
                bx = min(max(cx, 60 + bw / 2), W - 60 - bw / 2)
                by = max(cy - 148, PY0 - 70)  # 气泡抬高，避开终点旁曲线标签
                d.rounded_rectangle([bx - bw / 2, by - bh / 2, bx + bw / 2, by + bh / 2],
                                    int(26 * sc), fill=s["color"] + (245,))
                if mark_p > 0.25:
                    d.text((bx, by), text, font=f, fill=(255, 255, 255), anchor="mm")

        # 交点标记（供需均衡点）
        if self.intersect and mark_p > 0:
            hit = self.find_intersect()
            if hit:
                cx, cy = self.px(hit[0]), self.py(hit[1])
                dash_p = ease(clamp(mark_p / 0.5))
                # 虚线垂落两轴
                y = cy
                while y < PY1:
                    y2 = min(y + 22 * dash_p + 4, PY1)
                    d.line([cx, y, cx, y2], fill=GREY, width=4)
                    y += 40
                x = PX0
                while x < cx:
                    x2 = min(x + 22 * dash_p + 4, cx)
                    d.line([x, cy, x2, cy], fill=GREY, width=4)
                    x += 40
                r = 20 * pop(clamp((mark_p - 0.3) / 0.35))
                if r > 1:
                    d.ellipse([cx - r, cy - r, cx + r, cy + r],
                              fill=(255, 255, 255), outline=INK, width=7)
                if self.intersect_label and mark_p > 0.55:
                    lp = pop(clamp((mark_p - 0.55) / 0.35))
                    f = F(52)
                    tw = d.textlength(self.intersect_label, font=f)
                    bw, bh = (tw + 64) * lp, 92 * lp
                    bx, by = cx + bw / 2 + 44, cy - 84
                    bx = min(bx, W - 60 - bw / 2)
                    d.rounded_rectangle([bx - bw / 2, by - bh / 2,
                                         bx + bw / 2, by + bh / 2],
                                        int(26 * lp), fill=INK + (245,))
                    if mark_p > 0.75:
                        d.text((bx, by), self.intersect_label, font=f,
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
        print(f"curve done: {out} title={self.title} dur={self.dur}s "
              f"series={len(self.series)}")

def parse_points(s):
    pts = []
    for part in s.split(";"):
        x, y = part.split(",")
        pts.append((float(x), float(y)))
    return pts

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
    series_raw = pick("series", a.series)
    series = []
    if series_raw:
        raw = json.loads(series_raw) if isinstance(series_raw, str) else series_raw
        for k, s in enumerate(raw):
            series.append({
                "label": s.get("label", ""),
                "color": hex_col(s.get("color"), PALETTE[k % len(PALETTE)]),
                "points": [(float(x), float(y)) for x, y in s["points"]],
            })
    elif a.points or cfg.get("points"):
        pts_raw = a.points or cfg["points"]
        pts = parse_points(pts_raw) if isinstance(pts_raw, str) else \
            [(float(x), float(y)) for x, y in pts_raw]
        series.append({"label": pick("label", a.label) or "",
                       "color": hex_col(pick("color", a.color), BLUE),
                       "points": pts})
    else:
        sys.exit("缺少 --points（单曲线）或 --series（多曲线 JSON）")
    for s in series:
        if len(s["points"]) < 2:
            sys.exit(f"曲线「{s['label']}」至少需要 2 个数据点")
    return {
        "title": title, "series": series,
        "xlabel": pick("xlabel", a.xlabel) or "",
        "ylabel": pick("ylabel", a.ylabel) or "",
        "unit": pick("unit", a.unit) or "",
        "decimals": pick("decimals", a.decimals),
        "intersect": bool(pick("intersect", True if a.intersect else None)),
        "intersect_label": pick("intersect_label", a.intersect_label) or "均衡点",
        "end_label": not a.no_end_label and cfg.get("end_label", True),
        "y_zero": not a.no_y_zero and cfg.get("y_zero", True),
        "dur": pick("dur", a.dur) or 6.0,
    }

if __name__ == "__main__":
    ap = argparse.ArgumentParser(
        description="曲线图动画（逐点绘制+终点标注，可选供需交点标记）")
    ap.add_argument("--title", help='标题，如 "复利：钱自己生钱"')
    ap.add_argument("--points", help='单曲线数据点 "x,y;x,y;..."，如 "0,1;10,1.63;30,4.32"')
    ap.add_argument("--label", help='单曲线标签，如 "年化5%%"')
    ap.add_argument("--color", help="单曲线颜色 #RRGGBB（默认阿蓝 #1D78DB）")
    ap.add_argument("--series",
                    help='多曲线 JSON：[{"label":"需求","color":"#FF8228",'
                         '"points":[[0,10],[10,2]]}, ...]，逐条依次画出')
    ap.add_argument("--xlabel", help='x 轴标签，如 "年" / "数量"')
    ap.add_argument("--ylabel", help='y 轴标签，如 "万元" / "价格"')
    ap.add_argument("--unit", help='终点标注单位后缀，如 "万"')
    ap.add_argument("--decimals", type=int, help="终点标注小数位（默认自动去尾零）")
    ap.add_argument("--intersect", action="store_true",
                    help="标记前两条曲线交点（虚线垂落两轴），供需均衡点用")
    ap.add_argument("--intersect-label", dest="intersect_label",
                    help="交点标签（默认 均衡点）")
    ap.add_argument("--no-end-label", dest="no_end_label", action="store_true",
                    help="不显示终点数值气泡")
    ap.add_argument("--no-y-zero", dest="no_y_zero", action="store_true",
                    help="y 轴不强制从 0 起（默认从 0 起，避免夸大涨幅）")
    ap.add_argument("--dur", type=float, help="时长秒（默认 6）")
    ap.add_argument("--fps", type=int, default=30, help="帧率（默认 30）")
    ap.add_argument("--config", help="JSON 配置文件（字段同参数名，CLI 参数优先）")
    ap.add_argument("--out", required=True, help="输出 mp4 路径")
    a = ap.parse_args()
    CurveAnim(build_cfg(a)).render(a.out, a.fps)
