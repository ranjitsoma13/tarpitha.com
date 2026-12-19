#!/usr/bin/env python3
"""Render a 1080x1920 short video for a Tarpitha lesson (TikTok / YouTube Shorts).

Usage: python3 social/make_video.py <lesson id> [<lesson id> ...]
Writes social/out/lesson-<id>.mp4 with original ambient music (social/ambient.py) (and a -cover.jpg preview frame).
"""
import json, re, subprocess, sys, textwrap, urllib.request
sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import ambient
from scipy.io import wavfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "social" / "out"
CACHE = OUT / "img"
W, H = 1080, 1920
SS = 2                      # supersample for crisp text and smooth zoom
DUR, FPS = 12, 30
GOLD = (212, 170, 100)
FONT_DIR = "/usr/share/fonts/truetype/noto/"
F_TITLE = FONT_DIR + "NotoSerifDisplay-Regular.ttf"
F_ITALIC = FONT_DIR + "NotoSerifDisplay-Italic.ttf"
F_LABEL = FONT_DIR + "NotoSerif-Regular.ttf"


def closing_line(body: str) -> str:
    paras = [p.strip() for p in body.split("\n\n") if p.strip()]
    for p in paras:
        m = re.match(r"(?i)in (essence|short)\s*:\s*(.+)", p)
        if m:
            s = m.group(2).strip()
            return s[0].upper() + s[1:]
    last = paras[-1]
    if len(last) <= 150:
        return last
    sents = re.split(r"(?<=[.!?])\s+", last)
    out = ""
    for s in reversed(sents):
        if len(s) + len(out) > 150:
            break
        out = (s + " " + out).strip()
    return out or sents[-1]


def fit(draw, text, font_path, max_w, max_lines, start, minimum):
    size = start
    while size >= minimum:
        font = ImageFont.truetype(font_path, size * SS)
        for width in range(40, 8, -1):
            lines = textwrap.wrap(text, width)
            if all(draw.textlength(l, font=font) <= max_w * SS for l in lines):
                break
        if len(lines) <= max_lines:
            return font, lines
        size -= 4
    return font, lines


def background(lesson):
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{lesson['id']}.jpg"
    url = lesson.get("image") or "https://images.unsplash.com/photo-1499209974431-9dddcece7f88?w=1200&q=80&auto=format&fit=crop"
    if not path.exists():
        url = re.sub(r"w=\d+", "w=2400", url)
        urllib.request.urlretrieve(url, path)
    img = Image.open(path).convert("RGB")
    # cover-crop to 9:16
    tw, th = W * SS, H * SS
    scale = max(tw / img.width, th / img.height)
    img = img.resize((round(img.width * scale), round(img.height * scale)), Image.LANCZOS)
    l, t = (img.width - tw) // 2, (img.height - th) // 2
    img = img.crop((l, t, l + tw, t + th))
    img = ImageEnhance.Brightness(img).enhance(0.55)
    # soft dark gradient toward the middle/bottom for legibility
    grad = Image.new("L", (1, th))
    for y in range(th):
        grad.putpixel((0, y), int(150 * min(1, max(0, (y / th - 0.15) / 0.6))))
    img = Image.composite(Image.new("RGB", img.size, (12, 10, 8)), img, grad.resize(img.size))
    return img


def text_layer(lesson, part):
    layer = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cx = W * SS // 2
    shadow = layer.copy()
    sd = ImageDraw.Draw(shadow)

    def put(y, line, font, fill):
        w = d.textlength(line, font=font)
        sd.text((cx - w / 2 + 3 * SS, y + 3 * SS), line, font=font, fill=(0, 0, 0, 160))
        d.text((cx - w / 2, y), line, font=font, fill=fill)

    if part == 1:
        label = ImageFont.truetype(F_LABEL, 30 * SS)
        if lesson.get("type") == "story":
            # "Wisdom in practice" stories: series label, then the subject (company/person, year).
            put(470 * SS, "W I S D O M   I N   P R A C T I C E", label, GOLD + (255,))
            if lesson.get("subject"):
                put(530 * SS, lesson["subject"], ImageFont.truetype(F_ITALIC, 46 * SS), (240, 225, 200, 255))
            top = 640
        else:
            put(520 * SS, f"T A R P I T H A   ·   {lesson['theme'].upper()}", label, GOLD + (255,))
            top = 590
        d.line([(cx - 60 * SS, top * SS), (cx + 60 * SS, top * SS)], fill=GOLD + (255,), width=2 * SS)
        font, lines = fit(d, lesson["title"], F_TITLE, 900, 7, 84, 52)
        lh = font.size * 1.28
        y = (top + 60) * SS
        for line in lines:
            put(y, line, font, (255, 252, 245, 255))
            y += lh
    else:
        font, lines = fit(d, closing_line(lesson["body"]), F_ITALIC, 860, 5, 52, 38)
        lh = font.size * 1.35
        y = (1700 * SS) - lh * len(lines) - 90 * SS
        for line in lines:
            put(y, line, font, (240, 225, 200, 255))
            y += lh
        put(1730 * SS, "tarpitha.com", ImageFont.truetype(F_LABEL, 34 * SS), GOLD + (255,))
    shadow = shadow.filter(ImageFilter.GaussianBlur(6 * SS))
    return Image.alpha_composite(shadow, layer).resize((W, H), Image.LANCZOS)


def render(lesson):
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / "tmp"
    tmp.mkdir(exist_ok=True)
    background(lesson).save(tmp / "bg.png")
    text_layer(lesson, 1).save(tmp / "t1.png")
    text_layer(lesson, 2).save(tmp / "t2.png")
    wavfile.write(tmp / "music.wav", ambient.SR, ambient.generate(lesson["id"], DUR))
    out = OUT / f"lesson-{lesson['id']}.mp4"
    frames = DUR * FPS
    fc = (
        f"[0:v]zoompan=z='1+0.08*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
        f":d={frames}:s={W}x{H}:fps={FPS},format=yuv420p[bg];"
        f"[1:v]format=rgba,fade=t=in:st=0.6:d=1.2:alpha=1[a];"
        f"[2:v]format=rgba,fade=t=in:st=4.5:d=1.2:alpha=1[b];"
        f"[bg][a]overlay=0:0[v1];[v1][b]overlay=0:0,fade=t=out:st={DUR-0.8}:d=0.8,format=yuv420p[v]"
    )
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error",
        "-loop", "1", "-framerate", str(FPS), "-t", str(DUR), "-i", str(tmp / "bg.png"),
        "-loop", "1", "-framerate", str(FPS), "-t", str(DUR), "-i", str(tmp / "t1.png"),
        "-loop", "1", "-framerate", str(FPS), "-t", str(DUR), "-i", str(tmp / "t2.png"),
        "-i", str(tmp / "music.wav"),
        "-filter_complex", fc, "-map", "[v]", "-map", "3:a",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(FPS),
        "-c:a", "aac", "-b:a", "160k", "-t", str(DUR), "-movflags", "+faststart", str(out),
    ], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "8", "-i", str(out),
                    "-frames:v", "1", str(OUT / f"lesson-{lesson['id']}-cover.jpg")], check=True)
    return out


if __name__ == "__main__":
    lessons = {l["id"]: l for l in json.load(open(ROOT / "lessons.json"))}
    for arg in sys.argv[1:]:
        print(render(lessons[int(arg)]))
