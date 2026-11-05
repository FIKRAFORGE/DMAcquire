import math
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)
ROOT_DIR = Path(__file__).resolve().parent.parent

def load_font(font_name: str, size: int):
    font_paths = [
        Path(f"C:/Windows/Fonts/{font_name}.ttf"),
        Path(f"C:/Windows/Fonts/{font_name}.otf"),
    ]
    for p in font_paths:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()

def draw_gradient(draw_target: Image.Image, top_color, bot_color):
    w, h = draw_target.size
    base = Image.new("RGBA", (w, h))
    pixels = []
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(top_color[0] + (bot_color[0] - top_color[0]) * t)
        g = int(top_color[1] + (bot_color[1] - top_color[1]) * t)
        b = int(top_color[2] + (bot_color[2] - top_color[2]) * t)
        for _ in range(w):
            pixels.append((r, g, b, 255))
    base.putdata(pixels)
    draw_target.paste(base, (0, 0))

def draw_liquid_waves(canvas: Image.Image, width: int, height: int, dark_mode: bool = False):
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Multi-layered fluid waves
    if not dark_mode:
        waves = [
            # (base_y_ratio, amplitude, freq, phase, color_rgba)
            (0.50, 0.05, 1.8, 0.0, (14, 116, 144, 75)),
            (0.58, 0.06, 2.2, 1.3, (6, 182, 212, 95)),
            (0.66, 0.07, 1.6, 2.7, (14, 165, 233, 110)),
            (0.74, 0.06, 2.0, 4.1, (2, 132, 199, 130)),
            (0.82, 0.05, 1.4, 0.8, (3, 105, 161, 160)),
            (0.89, 0.04, 2.4, 2.1, (7, 89, 133, 190)),
        ]
    else:
        waves = [
            (0.48, 0.05, 1.9, 0.2, (8, 145, 178, 60)),
            (0.56, 0.06, 2.1, 1.5, (14, 165, 233, 85)),
            (0.64, 0.07, 1.7, 2.9, (56, 189, 248, 105)),
            (0.72, 0.06, 2.3, 4.3, (14, 116, 144, 135)),
            (0.80, 0.05, 1.5, 1.0, (3, 105, 161, 165)),
            (0.88, 0.04, 2.5, 2.4, (2, 84, 130, 205)),
        ]

    for base_y_ratio, amp_ratio, freq, phase, color in waves:
        base_y = height * base_y_ratio
        amp = height * amp_ratio
        pts = [(0, height)]
        step = 4
        for x in range(0, width + step, step):
            nx = x / width
            y = base_y + amp * math.sin(nx * 2 * math.pi * freq + phase)
            y += (amp * 0.4) * math.cos(nx * 4 * math.pi * freq - phase * 0.5)
            pts.append((x, y))
        pts.append((width, height))
        draw.polygon(pts, fill=color)

    # Thin glowing crest lines
    line_overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    line_draw = ImageDraw.Draw(line_overlay)
    crest_color = (125, 211, 252, 160) if not dark_mode else (56, 189, 248, 200)

    for base_y_ratio, amp_ratio, freq, phase, _ in waves[2:5]:
        base_y = height * base_y_ratio
        amp = height * amp_ratio
        pts = []
        step = 4
        for x in range(0, width + step, step):
            nx = x / width
            y = base_y + amp * math.sin(nx * 2 * math.pi * freq + phase)
            y += (amp * 0.4) * math.cos(nx * 4 * math.pi * freq - phase * 0.5)
            pts.append((x, y))
        line_draw.line(pts, fill=crest_color, width=max(1, int(width * 0.003)))

    # Faint telemetry / data nodes
    pts_telemetry = []
    t_y_base = height * 0.72
    t_amp = height * 0.05
    for i in range(8):
        nx = (i + 0.5) / 8.0
        x = nx * width
        y = t_y_base + t_amp * math.sin(nx * 2 * math.pi * 2.0 + 4.1)
        pts_telemetry.append((x, y))
        r = max(2, int(width * 0.007))
        line_draw.ellipse((x - r, y - r, x + r, y + r), fill=(224, 242, 254, 220))

    canvas.paste(overlay, (0, 0), overlay)
    canvas.paste(line_overlay, (0, 0), line_overlay)

def render_wizard_large(target_w: int, target_h: int, dark_mode: bool = False) -> Image.Image:
    # 2x supersampling for high fidelity
    scale = 2
    sw, sh = target_w * scale, target_h * scale
    canvas = Image.new("RGBA", (sw, sh))

    # Background gradient: deep technical navy to dark cyan
    if not dark_mode:
        top_col = (10, 25, 47)       # Deep slate navy
        bot_col = (12, 74, 96)       # Rich deep cyan-slate
    else:
        top_col = (7, 12, 22)        # Obsidian navy
        bot_col = (8, 45, 66)        # Deep shadow teal

    draw_gradient(canvas, top_col, bot_col)
    draw_liquid_waves(canvas, sw, sh, dark_mode=dark_mode)

    # Load and place DMAcquire logo
    logo_path = ROOT_DIR / "LOGO ICON.png"
    if logo_path.exists():
        raw_logo = Image.open(logo_path).convert("RGBA")
        # Extract top circular emblem
        w, h = raw_logo.size
        emblem = raw_logo.crop((176, 33, 1258, 1101))

        # Size of emblem: roughly 52% of width
        emblem_w = int(sw * 0.54)
        emblem_h = int(emblem_w * (emblem.height / emblem.width))
        emblem_resized = emblem.resize((emblem_w, emblem_h), Image.Resampling.LANCZOS)

        # Place emblem in upper third
        ex = (sw - emblem_w) // 2
        ey = int(sh * 0.12)

        # Subtle glowing backplate for emblem
        glow = Image.new("RGBA", (emblem_w + 40, emblem_h + 40), (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow)
        glow_col = (14, 165, 233, 50) if not dark_mode else (56, 189, 248, 60)
        glow_draw.ellipse((0, 0, emblem_w + 39, emblem_h + 39), fill=glow_col)
        glow = glow.filter(ImageFilter.GaussianBlur(radius=16))
        canvas.paste(glow, (ex - 20, ey - 20), glow)

        # Composite emblem
        canvas.paste(emblem_resized, (ex, ey), emblem_resized)

        # Typography below emblem
        draw = ImageDraw.Draw(canvas)
        title_font = load_font("segoeuib", int(sw * 0.105))
        sub_font = load_font("segoeui", int(sw * 0.040))
        pub_font = load_font("segoeuisb", int(sw * 0.038))

        # "DMAcquire"
        title_text = "DMAcquire"
        tb = draw.textbbox((0, 0), title_text, font=title_font)
        tw = tb[2] - tb[0]
        tx = (sw - tw) // 2
        ty = ey + emblem_h + int(sh * 0.04)

        # Subtle title drop shadow
        draw.text((tx + 2, ty + 2), title_text, font=title_font, fill=(5, 15, 30, 180))
        draw.text((tx, ty), title_text, font=title_font, fill=(240, 249, 255, 255))

        # "DATA ACQUISITION"
        sub_text = "DATA ACQUISITION"
        sb = draw.textbbox((0, 0), sub_text, font=sub_font)
        sw_text = sb[2] - sb[0]
        sx = (sw - sw_text) // 2
        sy = ty + (tb[3] - tb[1]) + int(sh * 0.012)
        sub_color = (186, 230, 253, 230) if not dark_mode else (125, 211, 252, 220)
        draw.text((sx, sy), sub_text, font=sub_font, fill=sub_color)

        # Publisher pill at bottom
        pill_text = "FIKRAFORGE"
        pb = draw.textbbox((0, 0), pill_text, font=pub_font)
        pw = pb[2] - pb[0]
        ph = pb[3] - pb[1]
        px = (sw - pw) // 2
        py = sh - int(sh * 0.065)

        # Pill background
        pad_x, pad_y = int(sw * 0.04), int(sh * 0.008)
        pill_rect = (px - pad_x, py - pad_y, px + pw + pad_x, py + ph + pad_y)
        pill_bg = (15, 23, 42, 140) if not dark_mode else (15, 23, 42, 180)
        draw.rounded_rectangle(pill_rect, radius=int(sh * 0.012), fill=pill_bg)
        draw.text((px, py), pill_text, font=pub_font, fill=(148, 163, 184, 210))

    # Downsample to target size
    final_img = canvas.resize((target_w, target_h), Image.Resampling.LANCZOS).convert("RGB")
    return final_img

def render_wizard_small(target_sz: int, dark_mode: bool = False) -> Image.Image:
    scale = 3
    s = target_sz * scale
    canvas = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Rounded liquid emblem background
    if not dark_mode:
        grad_top = (15, 35, 65)
        grad_bot = (14, 116, 144)
        border_col = (56, 189, 248, 180)
    else:
        grad_top = (10, 18, 32)
        grad_bot = (8, 75, 102)
        border_col = (14, 165, 233, 200)

    # Base rounded rect
    margin = int(s * 0.06)
    rect = (margin, margin, s - margin, s - margin)
    r = int(s * 0.22)

    # Create gradient badge
    badge = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    b_draw = ImageDraw.Draw(badge)
    b_draw.rounded_rectangle(rect, radius=r, fill=grad_top)

    # Mask with liquid wave
    wave_mask = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    w_draw = ImageDraw.Draw(wave_mask)
    pts = [(margin, s - margin)]
    for x in range(margin, s - margin + 2, 2):
        nx = (x - margin) / (s - 2 * margin)
        y = (s * 0.55) + (s * 0.08) * math.sin(nx * 2 * math.pi * 1.5 + 0.8)
        pts.append((x, y))
    pts.append((s - margin, s - margin))
    w_draw.polygon(pts, fill=grad_bot)

    badge.paste(w_draw._image, (0, 0), w_draw._image)
    b_draw.rounded_rectangle(rect, radius=r, outline=border_col, width=max(1, int(s * 0.025)))

    canvas.paste(badge, (0, 0), badge)

    # Draw logo emblem in center
    logo_path = ROOT_DIR / "LOGO ICON.png"
    if logo_path.exists():
        raw_logo = Image.open(logo_path).convert("RGBA")
        emblem = raw_logo.crop((176, 33, 1258, 1101))
        ew = int(s * 0.58)
        eh = int(ew * (emblem.height / emblem.width))
        emblem_resized = emblem.resize((ew, eh), Image.Resampling.LANCZOS)
        ex = (s - ew) // 2
        ey = (s - eh) // 2
        canvas.paste(emblem_resized, (ex, ey), emblem_resized)

    # Downsample
    final_img = canvas.resize((target_sz, target_sz), Image.Resampling.LANCZOS).convert("RGB")
    return final_img

def main():
    print("Generating liquid-style installer assets...")

    sizes_large = [
        ("wizard_large.bmp", 164, 314, False),
        ("wizard_large_150.bmp", 246, 471, False),
        ("wizard_large_200.bmp", 328, 628, False),
        ("wizard_large_dark.bmp", 164, 314, True),
        ("wizard_large_dark_150.bmp", 246, 471, True),
        ("wizard_large_dark_200.bmp", 328, 628, True),
    ]

    for fname, w, h, dark in sizes_large:
        out_path = ASSETS_DIR / fname
        img = render_wizard_large(w, h, dark_mode=dark)
        img.save(out_path, "BMP")
        print(f"Generated {fname} ({w}x{h})")

    sizes_small = [
        ("wizard_small.bmp", 55, False),
        ("wizard_small_150.bmp", 83, False),
        ("wizard_small_200.bmp", 110, False),
        ("wizard_small_dark.bmp", 55, True),
        ("wizard_small_dark_150.bmp", 83, True),
        ("wizard_small_dark_200.bmp", 110, True),
    ]

    for fname, sz, dark in sizes_small:
        out_path = ASSETS_DIR / fname
        img = render_wizard_small(sz, dark_mode=dark)
        img.save(out_path, "BMP")
        print(f"Generated {fname} ({sz}x{sz})")

    print("All installer assets successfully generated.")

if __name__ == "__main__":
    main()
