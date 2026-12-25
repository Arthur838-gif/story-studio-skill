#!/usr/bin/env python3
"""选题钩子开场（参数化模板，技能版）。

结构：顶部品牌小字「<账号名> · 今天讲」+ 大标题选题名 + 一句钩子问句，
背景为阿蓝阿橙定妆图 duo.png（缓慢推近），纯代码动画无 AI 生图。
1080x1920 30fps，默认 2.4s，含合成音效（两声 tick + 标题弹出音）。

账号参数化：--account（默认「看懂一点」）改品牌小字；--subtitle
（默认「看懂一点，判断就稳一点」）为账号口号，定版钩子画面不显示口号，
仅在传 --show-subtitle 时于钩子句下方小字显示（与片尾参数保持一致，
换账号时两处一起改）。定妆图路径 --duo 参数化：不传时依次找
环境变量 KANDONG_DUO、账号项目 characters/duo.png（相对技能位置）、
脚本同级 ../characters/duo.png。

用法：
  python3 make_hook.py --title 囚徒困境 \
      --hook "为什么两个聪明人，偏偏选了最差的结果？" \
      --out hook-qiutu.mp4 [--dur 2.4]

带配音（推荐）：先用固定音色合成「今天讲<选题名>。<钩子问句>」，
钩子时长 = 配音时长 + 0.4s 尾留，原合成音效自动压低混入：
  python3 make_hook.py --title 囚徒困境 \
      --hook "为什么两个聪明人，偏偏选了最差的结果？" \
      --voice hook-qiutu-voice.mp3 --dur 4.72 \
      --out hook-qiutu.mp4
"""
import argparse, math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H, FPS = 1080, 1920, 30
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
REG = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
if not os.path.exists(BOLD):
    BOLD = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"
if not os.path.exists(REG):
    REG = BOLD

INK = (35, 45, 65); BLUE = (29, 120, 219); ORANGE = (255, 130, 40)
GREY = (100, 110, 130); CREAM = (248, 246, 240)
HERE = os.path.dirname(os.path.abspath(__file__))

def resolve_duo(explicit=None):
    """定妆图路径：--duo 显式 > 环境变量 > 账号项目（相对技能位置）> 项目内布局。"""
    if explicit:
        if not os.path.exists(explicit):
            sys.exit(f"--duo 定妆图不存在: {explicit}")
        return explicit
    candidates = [
        os.environ.get("KANDONG_DUO", ""),
        # 技能位置: custom-skills/story-studio/modules/knowledge-writing/scripts/
        os.path.join(HERE, "..", "..", "..", "..", "..",
                     "your_files", "kandong", "characters", "duo.png"),
        os.path.join(HERE, "..", "characters", "duo.png"),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return os.path.normpath(c)
    sys.exit("找不到定妆图 duo.png，请用 --duo 指定路径"
             "（账号项目 characters/duo.png）")

def clamp01(x): return max(0.0, min(1.0, x))
def ease_out_back(x, s=1.7):
    x = clamp01(x); return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2
def ease_out_cubic(x):
    x = clamp01(x); return 1 - (1 - x) ** 3
def lerp(a, b, t): return a + (b - a) * t

def wrap_text(d, text, font, max_w):
    lines, cur = [], ""
    for ch in text:
        if d.textlength(cur + ch, font=font) > max_w and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    return lines

class Hook:
    def __init__(self, title, hook, dur, voice=None, voice_delay=0.15,
                 account="看懂一点", subtitle="看懂一点，判断就稳一点",
                 show_subtitle=False, duo=None):
        self.title, self.hook, self.dur = title, hook, dur
        self.voice, self.voice_delay = voice, voice_delay
        self.account, self.subtitle = account, subtitle
        self.show_subtitle = show_subtitle
        bg = Image.open(resolve_duo(duo)).convert("RGB").resize((W, H), Image.LANCZOS)
        # 上半部压一层奶油渐变，保证标题区干净（定妆图上半本就是留白）
        veil = Image.new("L", (1, H))
        for y in range(H):
            veil.putpixel((0, y), int(235 * clamp01((980 - y) / 520)))
        cream = Image.new("RGB", (W, H), CREAM)
        self.bg = Image.composite(cream, bg, veil.resize((W, H)))

    def frame(self, t):
        # 背景缓慢推近（1.00→1.05）
        s = 1.0 + 0.05 * ease_out_cubic(t / self.dur)
        bw, bh = int(W * s), int(H * s)
        im = self.bg.resize((bw, bh), Image.LANCZOS).crop(
            ((bw - W) // 2, int((bh - H) * 0.72), (bw - W) // 2 + W,
             int((bh - H) * 0.72) + H))
        d = ImageDraw.Draw(im, "RGBA")

        # 1) 顶部品牌小字 + 蓝橙双色小棋子点，0.05s 淡入下滑
        p = ease_out_cubic((t - 0.05) / 0.35)
        if p > 0:
            y = lerp(150, 185, p); a = int(255 * p)
            f = ImageFont.truetype(REG, 46)
            brand = f"{self.account} · 今天讲"
            tw = d.textlength(brand, font=f)
            d.text((W / 2, y), brand, font=f, fill=GREY + (a,), anchor="mm")
            for sign, col in ((-1, BLUE), (1, ORANGE)):
                cx = W / 2 + sign * (tw / 2 + 44)
                d.ellipse([cx - 15, y - 15, cx + 15, y + 15], fill=col + (a,))

        # 2) 大标题选题名 0.25s 弹性弹出（字号按长度自适应）
        tp = clamp01((t - 0.25) / 0.45)
        if tp > 0:
            base = 168 if len(self.title) <= 5 else (138 if len(self.title) <= 7 else 112)
            size = max(12, int(base * ease_out_back(tp)))
            f = ImageFont.truetype(BOLD, size)
            a = int(255 * clamp01(tp * 1.7))
            d.text((W / 2, 400), self.title, font=f, fill=INK + (a,), anchor="mm")
            # 标题下蓝橙双色短线展开
            e = ease_out_cubic((t - 0.55) / 0.4)
            if e > 0:
                lw = 190 * e
                d.line([W / 2 - lw - 8, 540, W / 2 - 8, 540], fill=BLUE + (a,), width=10)
                d.line([W / 2 + 8, 540, W / 2 + lw + 8, 540], fill=ORANGE + (a,), width=10)

        # 3) 钩子问句 0.75s 上滑淡入（自动折行，问号橙色强调）
        hp = ease_out_cubic((t - 0.75) / 0.45)
        if hp > 0:
            f = ImageFont.truetype(BOLD, 64)
            lines = wrap_text(d, self.hook, f, 880)
            y0 = lerp(665, 618, hp); a = int(255 * hp)
            for i, line in enumerate(lines):
                y = y0 + i * 96
                if line.endswith("？") or line.endswith("?"):
                    body, mark = line[:-1], line[-1]
                    bw_ = d.textlength(body, font=f); mw = d.textlength(mark, font=f)
                    x = W / 2 - (bw_ + mw) / 2
                    d.text((x, y), body, font=f, fill=INK + (a,), anchor="lm")
                    d.text((x + bw_, y), mark, font=f, fill=ORANGE + (a,), anchor="lm")
                else:
                    d.text((W / 2, y), line, font=f, fill=INK + (a,), anchor="mm")

        # 4) 账号副标题（定版默认不显示，--show-subtitle 时钩子句下方小字淡入）
        if self.show_subtitle and self.subtitle:
            sp = ease_out_cubic((t - 1.15) / 0.4)
            if sp > 0:
                f = ImageFont.truetype(REG, 44)
                lines = wrap_text(d, self.hook, ImageFont.truetype(BOLD, 64), 880)
                y = 618 + len(lines) * 96 + 26
                d.text((W / 2, y), self.subtitle, font=f,
                       fill=GREY + (int(255 * sp),), anchor="mm")
        return im

    def synth_audio(self, path):
        sr = 44100
        audio = np.zeros(int(sr * self.dur), dtype=np.float64)
        def click(t0, freq, dur, gain):
            n = int(sr * dur); s = int(sr * t0)
            tt = np.arange(n) / sr
            sig = (np.sin(2 * np.pi * freq * tt) +
                   0.45 * np.sin(2 * np.pi * freq * 2.76 * tt)) * np.exp(-tt * 55) * gain
            audio[s:s + n] += sig[:max(0, len(audio) - s)]
        click(0.10, 1320, 0.09, 0.16)          # 品牌小字 tick
        click(0.30, 720, 0.20, 0.50)           # 标题落定（落子感）
        click(0.30, 1440, 0.12, 0.20)
        click(0.80, 1560, 0.10, 0.14)          # 钩子句轻点
        pcm = (np.clip(audio, -0.92, 0.92) * 32767).astype(np.int16)
        with wave.open(path, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr)
            wf.writeframes(pcm.tobytes())

    def render(self, out):
        wav = out + ".wav"; self.synth_audio(wav)
        cmd = ["ffmpeg", "-y", "-v", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", wav]
        if self.voice:
            # 配音为主、合成音效压低到 0.35 混入；配音略延迟等标题落定
            delay_ms = int(self.voice_delay * 1000)
            cmd += ["-i", self.voice,
                    "-filter_complex",
                    f"[1:a]volume=0.35[sfx];"
                    f"[2:a]adelay={delay_ms}|{delay_ms},apad[voice];"
                    f"[sfx][voice]amix=inputs=2:duration=first:normalize=0[a]",
                    "-map", "0:v", "-map", "[a]"]
        cmd += ["-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "128k", "-t", str(self.dur),
                "-movflags", "+faststart", out]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for n in range(int(FPS * self.dur)):
            proc.stdin.write(self.frame(n / FPS).tobytes())
        proc.stdin.close(); proc.wait()
        os.remove(wav)
        if proc.returncode != 0:
            sys.exit(f"ffmpeg failed: {proc.returncode}")
        print(f"hook done: {out} title={self.title} dur={self.dur}s")

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="选题钩子开场（账号名/副标题/定妆图可参数化）")
    ap.add_argument("--title", required=True, help="选题名，如 囚徒困境")
    ap.add_argument("--hook", required=True, help="钩子问句，一句")
    ap.add_argument("--out", required=True, help="输出 mp4 路径")
    ap.add_argument("--account", default="看懂一点",
                    help="账号名，显示在顶部品牌小字（默认 看懂一点）")
    ap.add_argument("--subtitle", default="看懂一点，判断就稳一点",
                    help="账号口号（默认 看懂一点，判断就稳一点；定版钩子不显示，"
                         "配 --show-subtitle 才显示，与片尾保持一致）")
    ap.add_argument("--show-subtitle", action="store_true",
                    help="在钩子句下方小字显示副标题（默认不显示）")
    ap.add_argument("--duo", help="阿蓝阿橙定妆图路径（默认自动找账号项目 "
                                   "characters/duo.png，或环境变量 KANDONG_DUO）")
    ap.add_argument("--dur", type=float, default=2.4,
                    help="时长秒（默认2.4；带配音时=配音时长+0.4尾留）")
    ap.add_argument("--voice", help="钩子配音 mp3（同账号固定音色读「今天讲X。问句」）")
    ap.add_argument("--voice-delay", type=float, default=0.15,
                    help="配音延迟秒，等标题落定（默认0.15）")
    a = ap.parse_args()
    Hook(a.title, a.hook, a.dur, a.voice, a.voice_delay,
         account=a.account, subtitle=a.subtitle,
         show_subtitle=a.show_subtitle, duo=a.duo).render(a.out)
