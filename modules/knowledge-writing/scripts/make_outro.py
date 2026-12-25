#!/usr/bin/env python3
"""品牌片尾（参数化模板，技能版）：2x2矩阵点亮 → 棋子落入右下格 →
账号名弹出 → 副标题+关注引导滑入。纯代码动画，配色与图表模板一致。
1080x1920 30fps，默认 3.0s，含合成音效（无外部音频资产依赖）。

账号参数化：--account（默认「看懂一点」，末尾 --accent-chars 个字
橙色强调）/ --subtitle（默认「看懂一点，判断就稳一点」，显示为口号，
--suffix 可改/清空）/ --follow 关注引导 / --piece-char 棋子字（默认「弈」）。

用法：
  python3 make_outro.py --out outro.mp4
  python3 make_outro.py --account 看懂一点 --subtitle 看懂一点，判断就稳一点 \
      --out outro.mp4 [--cover outro-cover.png] [--dur 3.0]
"""
import argparse, math, os, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
DUR = 3.0  # 设计时长；--dur 不同时各时点按比例缩放
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
if not os.path.exists(BOLD):
    BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
if not os.path.exists(REG):
    REG = BOLD

BG = (248, 246, 240); INK = (35, 45, 65); BLUE = (52, 110, 200)
ORANGE = (240, 140, 50); GREEN = (46, 170, 90); GREY = (120, 130, 150)
CELL_FILLS = [(226, 238, 252), (255, 238, 220), (220, 242, 226), (255, 232, 200)]
CELL_LINES = [BLUE, ORANGE, GREEN, ORANGE]

# 网格几何
CW = 300; GAP = 26
GX = (W - (2 * CW + GAP)) // 2      # 227
GY = 430
def cell_box(i, j):
    x = GX + j * (CW + GAP); y = GY + i * (CW + GAP)
    return x, y, x + CW, y + CW
def cell_center(i, j):
    x0, y0, x1, y1 = cell_box(i, j)
    return (x0 + x1) / 2, (y0 + y1) / 2

def clamp01(x): return max(0.0, min(1.0, x))
def ease_out_back(x, s=1.9):
    x = clamp01(x); return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2
def ease_out_cubic(x):
    x = clamp01(x); return 1 - (1 - x) ** 3
def lerp(a, b, t): return a + (b - a) * t

def draw_piece(d, cx, cy, r, squash=1.0, char="弈"):
    """扁平圆形棋子：橙底白环，中心一字。squash<1 时压扁（落子挤压）。"""
    ry = r * squash
    # 投影
    d.ellipse([cx - r * 0.85, cy + ry * 0.78, cx + r * 0.85, cy + ry * 1.02],
              fill=(225, 220, 208))
    d.ellipse([cx - r, cy - ry, cx + r, cy + ry], fill=ORANGE)
    d.ellipse([cx - r * 0.78, cy - ry * 0.78, cx + r * 0.78, cy + ry * 0.78],
              fill=(255, 252, 246))
    d.ellipse([cx - r * 0.78, cy - ry * 0.78, cx + r * 0.78, cy + ry * 0.78],
              outline=ORANGE, width=5)
    f = ImageFont.truetype(BOLD, int(r * 0.95))
    d.text((cx, cy - ry * 0.04), char, font=f, fill=INK, anchor="mm")

def render_frame(t, account="看懂一点", subtitle="看懂一点，判断就稳一点",
                 suffix="下期见", follow="关注我",
                 piece_char="弈", accent_chars=3):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im, "RGBA")
    # 背景淡点阵
    for yy in range(120, H - 80, 90):
        for xx in range(90, W - 40, 90):
            d.ellipse([xx - 4, yy - 4, xx + 4, yy + 4], fill=(233, 230, 220))

    # 1) 四格依次点亮 0.15s 起，每格间隔 0.16s，弹出动画 0.28s
    order = [(0, 0), (0, 1), (1, 0), (1, 1)]
    for k, (i, j) in enumerate(order):
        p = clamp01((t - (0.15 + k * 0.16)) / 0.28)
        if p <= 0:
            continue
        s = ease_out_back(p)
        cx, cy = cell_center(i, j)
        half = CW / 2 * s
        # 点亮闪光：刚出现时填充更亮
        flash = 1 - clamp01((t - (0.15 + k * 0.16)) / 0.45)
        base = CELL_FILLS[k]
        fill = tuple(int(lerp(c, 255, flash * 0.55)) for c in base)
        d.rounded_rectangle([cx - half, cy - half, cx + half, cy + half],
                            radius=int(36 * s), fill=fill,
                            outline=CELL_LINES[k], width=6)
        # 格内小圆点标记（收益点意象），右下格留给棋子
        if (i, j) != (1, 1):
            r = 26 * s
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CELL_LINES[k])

    # 2) 棋子落入右下格：0.95s 从上方掉落，1.30s 落地弹跳
    pcx, pcy = cell_center(1, 1)
    if t >= 0.95:
        drop = clamp01((t - 0.95) / 0.35)
        # 重力加速下落
        y = lerp(pcy - 620, pcy, drop * drop)
        squash = 1.0
        if t >= 1.30:  # 落地挤压回弹
            bt = t - 1.30
            squash = 1 - 0.22 * math.exp(-bt * 14) * math.cos(bt * 34)
            y = pcy - (1 - squash) * 40
            # 落子涟漪圈
            rp = clamp01(bt / 0.45)
            if rp < 1:
                rr = lerp(90, 210, ease_out_cubic(rp))
                alpha = int(160 * (1 - rp))
                d.ellipse([pcx - rr, pcy - rr * 0.92, pcx + rr, pcy + rr * 0.92],
                          outline=ORANGE + (alpha,), width=7)
        draw_piece(d, pcx, y, 108, squash, piece_char)

    # 3) 账号名弹出 1.45s（缩放回弹+淡入，字号按长度自适应）
    tp = clamp01((t - 1.45) / 0.42)
    if tp > 0:
        s = ease_out_back(tp, 1.6)
        base = 118 if len(account) <= 6 else (100 if len(account) <= 8 else 84)
        size = max(10, int(base * s))
        f = ImageFont.truetype(BOLD, size)
        # 逐字上色：末尾 accent_chars 个字橙色（如「博弈论」）
        widths = [d.textlength(ch, font=f) for ch in account]
        total = sum(widths)
        x = W / 2 - total / 2
        alpha = int(255 * clamp01(tp * 1.6))
        for idx, ch in enumerate(account):
            col = ORANGE if idx >= len(account) - accent_chars else INK
            d.text((x + widths[idx] / 2, 1245), ch, font=f,
                   fill=col + (alpha,), anchor="mm")
            x += widths[idx]

    # 4) 副标题滑入 1.95s + 两侧短线展开
    sp = clamp01((t - 1.95) / 0.45)
    if sp > 0 and subtitle:
        e = ease_out_cubic(sp)
        y = lerp(1425, 1392, e)
        alpha = int(255 * e)
        f2 = ImageFont.truetype(REG, 52)
        sub = f"{subtitle} · {suffix}" if suffix else subtitle
        d.text((W / 2, y), sub, font=f2, fill=GREY + (alpha,), anchor="mm")
        tw = d.textlength(sub, font=f2)
        line_len = 90 * e
        for sign in (-1, 1):
            x0 = W / 2 + sign * (tw / 2 + 36)
            x1 = x0 + sign * line_len
            d.line([x0, y, x1, y], fill=BLUE + (alpha,), width=6)

    # 5) 关注引导小字 2.25s 淡入
    fp = clamp01((t - 2.25) / 0.4)
    if fp > 0 and follow:
        f3 = ImageFont.truetype(REG, 44)
        d.text((W / 2, 1510), follow, font=f3,
               fill=BLUE + (int(255 * ease_out_cubic(fp)),), anchor="mm")
    return im

def synth_audio(path, dur=DUR):
    """合成音效：四格轻 tick + 落子木鱼声 + 标题弹出上扬音。无外部音频。
    dur 与设计时长不同时，音效时点按比例缩放。"""
    sr = 44100
    scale = dur / DUR
    audio = np.zeros(int(sr * dur), dtype=np.float64)
    def add_click(t0, freq, dur, gain):
        t0, dur = t0 * scale, dur * scale
        n = int(sr * dur); s = int(sr * t0)
        tt = np.arange(n) / sr
        env = np.exp(-tt * 55)
        sig = (np.sin(2 * np.pi * freq * tt) +
               0.45 * np.sin(2 * np.pi * freq * 2.76 * tt)) * env * gain
        audio[s:s + n] += sig[:max(0, len(audio) - s)]
    for k in range(4):                       # 格子点亮 tick
        add_click(0.15 + k * 0.16, 1540 - k * 130, 0.09, 0.16)  # 下行 tick，收尾感
    add_click(1.30, 720, 0.22, 0.55)         # 落子声（低沉木鱼）
    add_click(1.30, 1440, 0.12, 0.22)
    # 标题下行收束音 1.45s：1040→520Hz 滑音
    n = int(sr * 0.38 * scale); s = int(sr * 1.45 * scale)
    tt = np.arange(n) / sr
    freq = 1040 * (2 ** (-tt / (0.38 * scale)))
    phase = 2 * np.pi * np.cumsum(freq) / sr
    env = np.sin(np.pi * np.clip(tt / (0.38 * scale), 0, 1)) ** 1.5
    audio[s:s + n] += np.sin(phase) * env * 0.30
    add_click(1.98, 880, 0.10, 0.14)         # 副标题轻点
    add_click(2.28, 660, 0.14, 0.12)         # 关注引导收束点
    audio = np.clip(audio, -0.92, 0.92)
    pcm = (audio * 32767).astype(np.int16)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())

def render(out, dur=DUR, cover=None, **kw):
    """逐帧 PIL 渲染 -> ffmpeg 管道成片（含合成音效）。"""
    k = dur / DUR  # 时点缩放：帧时刻映射回设计时间轴
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, "outro-audio.wav")
        synth_audio(wav, dur)
        cmd = ["ffmpeg", "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", wav,
               "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
               "-t", str(dur), "-movflags", "+faststart", out]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for n in range(int(FPS * dur)):
            proc.stdin.write(render_frame(n / FPS / k, **kw).tobytes())
        proc.stdin.close()
        proc.wait()
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed: {proc.returncode}")
    if cover:
        render_frame(DUR - 1 / FPS, **kw).save(cover)
    print(f"outro done: {out} account={kw.get('account', '看懂一点')} dur={dur}s")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="品牌片尾（矩阵点亮→棋子落均衡格→账号名）")
    ap.add_argument("--out", required=True, help="输出 mp4 路径")
    ap.add_argument("--account", default="看懂一点",
                    help="账号名（默认 看懂一点）")
    ap.add_argument("--subtitle", default="看懂一点，判断就稳一点",
                    help="账号口号（默认 看懂一点，判断就稳一点；传空字符串不显示）")
    ap.add_argument("--suffix", default="下期见",
                    help="副标题后缀，显示为「副标题 · 后缀」（默认 下期见；空字符串去掉）")
    ap.add_argument("--follow", default="关注我",
                    help="关注引导小字（默认 关注我；空字符串不显示）")
    ap.add_argument("--piece-char", dest="piece_char", default="弈",
                    help="棋子中心字（默认 弈）")
    ap.add_argument("--accent-chars", dest="accent_chars", type=int, default=3,
                    help="账号名末尾橙色强调字数（默认 3）")
    ap.add_argument("--dur", type=float, default=DUR,
                    help="时长秒（默认 3.0，时点按比例缩放）")
    ap.add_argument("--cover", help="同时输出最后一帧封面 png 路径（可选）")
    a = ap.parse_args()
    render(a.out, dur=a.dur, cover=a.cover, account=a.account,
           subtitle=a.subtitle, suffix=a.suffix, follow=a.follow,
           piece_char=a.piece_char, accent_chars=a.accent_chars)
