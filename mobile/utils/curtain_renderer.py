"""
curtain_renderer.py
───────────────────
Mesin render layer gorden/vitrase/batangan/aksesoris offline menggunakan Pillow & NumPy.
Mendukung:
  - PNG transparan (cutout gorden asli dari barang)
  - Swatch tekstur kain opaque (dipadukan dengan pencahayaan lipatan 3D sinusoidal)
  - Template lipatan 3D bawaan dengan warna pilihan
  - Bukaan tengah (split_open) untuk gorden 2 panel kiri & kanan
  - Batang/rel silinder 3D dengan finial kiri & kanan
  - Bayangan tepi halus untuk menyatu dengan foto ruangan
"""

from collections import deque
import math
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def _remove_white_studio_bg(img: Image.Image, threshold: int = 232) -> Image.Image:
    """Menghapus latar studio putih/abu sangat terang di tepi luar dengan flood-fill."""
    rgba = img.convert("RGBA")
    arr = np.array(rgba, dtype=np.uint8)
    h, w, _ = arr.shape
    rgb = arr[:, :, :3].astype(np.int16)
    min_c = rgb.min(axis=2)
    max_c = rgb.max(axis=2)
    is_bg = (min_c >= threshold) & ((max_c - min_c) <= 22)

    visited = np.zeros((h, w), dtype=bool)
    q = deque()

    def _push(y: int, x: int) -> None:
        if not visited[y, x] and is_bg[y, x]:
            visited[y, x] = True
            q.append((y, x))

    for x in range(w):
        _push(0, x)
        _push(h - 1, x)
    for y in range(h):
        _push(y, 0)
        _push(y, w - 1)

    while q:
        cy, cx = q.popleft()
        if cy > 0:
            _push(cy - 1, cx)
        if cy + 1 < h:
            _push(cy + 1, cx)
        if cx > 0:
            _push(cy, cx - 1)
        if cx + 1 < w:
            _push(cy, cx + 1)

    alpha = arr[:, :, 3].copy()
    alpha[visited] = 0
    alpha_img = Image.fromarray(alpha, mode="L").filter(ImageFilter.GaussianBlur(radius=0.8))
    arr[:, :, 3] = np.array(alpha_img, dtype=np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def hex_to_rgb(color_hex: str) -> tuple[int, int, int]:
    """Konversi hex warna '#RRGGBB' menjadi tuple RGB (0..255)."""
    text = (color_hex or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(ch * 2 for ch in text)
    if len(text) != 6:
        return (122, 130, 120)
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except ValueError:
        return (122, 130, 120)


def _has_meaningful_alpha(img: Image.Image) -> bool:
    """True jika gambar memiliki piksel transparan nyata (cutout PNG)."""
    if img.mode not in ("RGBA", "LA") and "transparency" not in img.info:
        return False
    rgba = img.convert("RGBA")
    alpha = np.array(rgba.getchannel("A"))
    transparent_ratio = float(np.mean(alpha < 240))
    return transparent_ratio > 0.03


def _build_tiled_texture(foto_path: str, width: int, height: int, tint_rgb: tuple[int, int, int], use_tint: bool = False) -> np.ndarray:
    """Membangun array RGB (height, width, 3) dari tekstur swatch foto atau warna solid."""
    if foto_path and os.path.exists(foto_path):
        try:
            src = Image.open(foto_path).convert("RGB")
            sw, sh = src.size
            # Skala agar proporsional tidak pecah, lalu tile menutupi (width, height)
            target_tile_w = max(80, min(sw, max(120, width // 2)))
            scale = target_tile_w / max(1, sw)
            tile_h = max(80, int(sh * scale))
            tile = src.resize((target_tile_w, tile_h), Image.Resampling.LANCZOS)

            canvas = Image.new("RGB", (width, height))
            for y in range(0, height, tile_h):
                for x in range(0, width, target_tile_w):
                    canvas.paste(tile, (x, y))
            arr = np.array(canvas, dtype=np.float32)
            if use_tint:
                tint = np.array(tint_rgb, dtype=np.float32).reshape(1, 1, 3) / 255.0
                # Blend halus 25% tint agar motif kain tetap terlihat jelas
                arr = arr * 0.75 + (arr * tint) * 0.25
            return np.clip(arr, 0, 255)
        except Exception:
            pass

    arr = np.zeros((height, width, 3), dtype=np.float32)
    arr[:, :, 0] = tint_rgb[0]
    arr[:, :, 1] = tint_rgb[1]
    arr[:, :, 2] = tint_rgb[2]
    return arr


def _render_draped_panel(
    panel_w: int,
    panel_h: int,
    rgb_texture: np.ndarray,
    pleat_count: float,
    opacity: float,
    is_vitrase: bool,
) -> Image.Image:
    """Menerapkan pencahayaan lipatan 3D sinusoidal & gelombang tepi bawah pada satu panel kain."""
    panel_w = max(8, int(panel_w))
    panel_h = max(12, int(panel_h))
    pleats = max(2.0, float(pleat_count))

    x = np.linspace(0.0, pleats * 2.0 * np.pi, panel_w, dtype=np.float32)
    # Profil gelombang lipatan + harmonik kedua agar lebih realistis
    wave = np.sin(x) * 0.85 + np.sin(2.0 * x + 0.5) * 0.15
    if is_vitrase:
        shade_x = 0.82 + 0.18 * (wave * 0.5 + 0.5) * 1.15
    else:
        shade_x = 0.68 + 0.40 * (wave * 0.5 + 0.5)

    # Gradasi vertikal halus: sedikit lebih gelap tepat di bawah rel dan dekat lantai
    y = np.linspace(0.0, 1.0, panel_h, dtype=np.float32)
    shade_y = np.ones(panel_h, dtype=np.float32)
    top_band = y < 0.08
    shade_y[top_band] = 0.86 + (y[top_band] / 0.08) * 0.14
    bottom_band = y > 0.88
    shade_y[bottom_band] = 1.0 - ((y[bottom_band] - 0.88) / 0.12) * 0.08

    # Tambahan kerutan/heading halus di 4% paling atas
    heading = (y < 0.045).astype(np.float32)
    shade_map = shade_x[np.newaxis, :] * shade_y[:, np.newaxis]
    shade_map = shade_map - heading[:, np.newaxis] * (0.06 * (1.0 - (wave[np.newaxis, :] * 0.5 + 0.5)))

    shaded = np.clip(rgb_texture[:panel_h, :panel_w, :] * shade_map[:, :, np.newaxis], 0, 255).astype(np.uint8)

    # Alpha mask dengan tepi bawah sedikit bergelombang mengikuti lipatan
    hem_amp = min(6.0, max(2.0, panel_h * 0.012))
    bottom_edge = (panel_h - hem_amp) + (wave * 0.5 + 0.5) * (hem_amp - 0.5)
    yy = np.arange(panel_h, dtype=np.float32)[:, np.newaxis]
    alpha_mask = (yy <= bottom_edge[np.newaxis, :]).astype(np.float32)

    # Lipatan tepi kiri/kanan sedikit lebih rapi
    alpha_f = np.clip(alpha_mask * float(opacity) * 255.0, 0, 255).astype(np.uint8)

    rgba = np.dstack([shaded, alpha_f])
    return Image.fromarray(rgba, mode="RGBA")


def _apply_opacity(img: Image.Image, opacity: float) -> Image.Image:
    rgba = img.convert("RGBA")
    r, g, b, a = rgba.split()
    a_arr = np.clip(np.array(a, dtype=np.float32) * float(opacity), 0, 255).astype(np.uint8)
    return Image.merge("RGBA", (r, g, b, Image.fromarray(a_arr, mode="L")))


def _add_soft_shadow(img: Image.Image, offset_x: int = 4, offset_y: int = 6, blur: int = 8, strength: float = 0.28) -> Image.Image:
    """Menambahkan bayangan lembut di belakang alpha gambar."""
    pad = blur * 2 + max(abs(offset_x), abs(offset_y))
    w, h = img.size
    canvas = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    alpha = img.getchannel("A")
    shadow_alpha = np.clip(np.array(alpha, dtype=np.float32) * strength, 0, 255).astype(np.uint8)
    shadow = Image.new("RGBA", (w, h), (15, 18, 16, 0))
    shadow.putalpha(Image.fromarray(shadow_alpha, mode="L"))
    shadow = shadow.filter(ImageFilter.GaussianBlur(radius=blur))
    canvas.alpha_composite(shadow, (pad + offset_x, pad + offset_y))
    canvas.alpha_composite(img, (pad, pad))
    # Crop kembali ke ukuran (w, h) agar koordinat layer tetap presisi
    return canvas.crop((pad, pad, pad + w, pad + h))


def _render_rod(width_px: int, height_px: int, color_hex: str, opacity: float, has_shadow: bool) -> Image.Image:
    """Render batang/rel silinder 3D horizontal dengan finial kiri & kanan."""
    rgb = hex_to_rgb(color_hex)
    img = Image.new("RGBA", (width_px, height_px), (0, 0, 0, 0))

    rod_h = max(4, min(height_px // 2, 26))
    y_top = (height_px - rod_h) // 2
    finial_w = max(8, min(width_px // 14, int(rod_h * 1.45)))
    finial_h = max(rod_h + 4, min(height_px - 2, int(rod_h * 1.65)))
    finial_y = (height_px - finial_h) // 2

    # Shading silinder vertikal pada badan rel
    y_norm = np.linspace(0.0, 1.0, rod_h, dtype=np.float32)
    cyl = 0.65 + 0.55 * np.exp(-((y_norm - 0.30) ** 2) / 0.08) - 0.25 * (y_norm ** 2)
    cyl = np.clip(cyl, 0.35, 1.25)

    bar_w = max(4, width_px - finial_w * 2)
    bar_arr = np.zeros((rod_h, bar_w, 4), dtype=np.uint8)
    for c in range(3):
        bar_arr[:, :, c] = np.clip(rgb[c] * cyl[:, np.newaxis], 0, 255).astype(np.uint8)
    bar_arr[:, :, 3] = 255
    img.alpha_composite(Image.fromarray(bar_arr, mode="RGBA"), (finial_w, y_top))

    # Finial (tutup ujung kiri & kanan)
    draw = ImageDraw.Draw(img)
    dark = tuple(max(0, int(c * 0.68)) for c in rgb) + (255,)
    light = tuple(min(255, int(c * 1.15)) for c in rgb) + (255,)
    for fx in (0, width_px - finial_w):
        draw.ellipse([fx, finial_y, fx + finial_w, finial_y + finial_h], fill=dark)
        draw.ellipse(
            [fx + 2, finial_y + 2, fx + max(3, finial_w - 3), finial_y + max(3, finial_h // 2)],
            fill=light,
        )

    # Bracket kecil
    if width_px > 120:
        bracket_w = max(4, rod_h // 2)
        bracket_h = min(height_px, rod_h + 12)
        by = (height_px - bracket_h) // 2 + 2
        for bx in (int(width_px * 0.14), width_px // 2 - bracket_w // 2, int(width_px * 0.86) - bracket_w):
            draw.rounded_rectangle([bx, by, bx + bracket_w, by + bracket_h], radius=2, fill=dark)

    img = _apply_opacity(img, opacity)
    if has_shadow:
        img = _add_soft_shadow(img, offset_x=0, offset_y=4, blur=4, strength=0.30)
    return img


def render_curtain_layer(
    width_px: int,
    height_px: int,
    kategori: str,
    foto_path: str = "",
    color_hex: str = "#7A8278",
    pleat_count: int = 8,
    split_open: float = 0.0,
    opacity: float = 0.96,
    has_shadow: bool = True,
    nama: str = "",
) -> Image.Image:
    """Merender satu layer barang (Gorden, Vitrase, Batangan, Aksesoris) ke RGBA PIL.Image."""
    w = max(16, int(width_px))
    h = max(16, int(height_px))
    kat = (kategori or "Gorden").strip().capitalize()
    op = max(0.05, min(1.0, float(opacity)))
    split = max(0.0, min(0.75, float(split_open)))
    rgb = hex_to_rgb(color_hex)

    # Kategori Batangan
    if kat == "Batangan":
        if foto_path and os.path.exists(foto_path):
            try:
                src = Image.open(foto_path)
                if _has_meaningful_alpha(src):
                    resized = src.convert("RGBA").resize((w, h), Image.Resampling.LANCZOS)
                    out = _apply_opacity(resized, op)
                    return _add_soft_shadow(out, 0, 4, 4, 0.25) if has_shadow else out
                # Ambil warna rata-rata piksel produk (abaikan latar studio putih)
                arr = np.array(src.convert("RGB").resize((64, 64)), dtype=np.float32)
                fg_mask = arr.mean(axis=2) < 235
                if np.any(fg_mask):
                    avg = arr[fg_mask].mean(axis=0)
                else:
                    avg = arr.mean(axis=(0, 1))
                color_hex = "#{:02x}{:02x}{:02x}".format(int(avg[0]), int(avg[1]), int(avg[2]))
            except Exception:
                pass
        return _render_rod(w, h, color_hex, op, has_shadow)

    # Kategori Aksesoris
    if kat == "Aksesoris":
        if foto_path and os.path.exists(foto_path):
            try:
                src = Image.open(foto_path)
                if _has_meaningful_alpha(src):
                    rgba_acc = src.convert("RGBA")
                else:
                    rgba_acc = _remove_white_studio_bg(src)
                bbox = rgba_acc.getbbox()
                if bbox:
                    pad = 6
                    x1 = max(0, bbox[0] - pad)
                    y1 = max(0, bbox[1] - pad)
                    x2 = min(rgba_acc.width, bbox[2] + pad)
                    y2 = min(rgba_acc.height, bbox[3] + pad)
                    rgba_acc = rgba_acc.crop((x1, y1, x2, y2))
                rgba_acc.thumbnail((w, h), Image.Resampling.LANCZOS)
                canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                canvas.alpha_composite(rgba_acc, ((w - rgba_acc.width) // 2, (h - rgba_acc.height) // 2))
                out = _apply_opacity(canvas, op)
                return _add_soft_shadow(out, 2, 4, 5, 0.24) if has_shadow else out
            except Exception:
                pass
        # Template poni/aksesoris lipat minimalis
        tex = _build_tiled_texture("", w, h, rgb)
        out = _render_draped_panel(w, h, tex, max(4, pleat_count), op, is_vitrase=False)
        return _add_soft_shadow(out, 2, 5, 6, 0.25) if has_shadow else out

    # Kategori Gorden jenis Blind (Roller Blind, Zebra Blind, Vertical Blind)
    nama_low = (nama or "").lower()
    if kat == "Gorden" and "blind" in nama_low and foto_path and os.path.exists(foto_path):
        try:
            src_blind = Image.open(foto_path).convert("RGBA")
            canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            if "vertical" in nama_low and split > 0.01:
                panel_w = max(8, int(w * (1.0 - split) / 2.0))
                half_sw = max(1, src_blind.width // 2)
                left_b = src_blind.crop((0, 0, half_sw, src_blind.height)).resize((panel_w, h), Image.Resampling.LANCZOS)
                right_b = src_blind.crop((half_sw, 0, src_blind.width, src_blind.height)).resize((panel_w, h), Image.Resampling.LANCZOS)
                canvas.alpha_composite(left_b, (0, 0))
                canvas.alpha_composite(right_b, (w - panel_w, 0))
            else:
                vis_h = max(16, int(h * (1.0 - split))) if split > 0.01 else h
                resized_b = src_blind.resize((w, h), Image.Resampling.LANCZOS)
                if vis_h < h:
                    # Naikkan blind ke atas untuk roller/zebra blind
                    resized_b = resized_b.crop((0, h - vis_h, w, h))
                # Shading halus atas & bawah agar menyatu dengan ruangan
                b_arr = np.array(resized_b, dtype=np.float32)
                yy = np.linspace(0.0, 1.0, b_arr.shape[0], dtype=np.float32)
                shade = np.ones(b_arr.shape[0], dtype=np.float32)
                top_m = yy < 0.06
                shade[top_m] = 0.90 + (yy[top_m] / 0.06) * 0.10
                bot_m = yy > 0.94
                shade[bot_m] = 1.0 - ((yy[bot_m] - 0.94) / 0.06) * 0.06
                b_arr[:, :, :3] = np.clip(b_arr[:, :, :3] * shade[:, np.newaxis, np.newaxis], 0, 255)
                canvas.alpha_composite(Image.fromarray(b_arr.astype(np.uint8), mode="RGBA"), (0, 0))
            out = _apply_opacity(canvas, op)
            return _add_soft_shadow(out, 2, 5, 7, 0.26) if has_shadow else out
        except Exception:
            pass

    # Kategori Gorden / Vitrase
    is_vitrase = kat == "Vitrase"

    # Jika barang memiliki PNG cutout transparan
    if foto_path and os.path.exists(foto_path):
        try:
            src = Image.open(foto_path)
            if _has_meaningful_alpha(src):
                rgba_src = src.convert("RGBA")
                if split > 0.01:
                    panel_w = max(8, int(w * (1.0 - split) / 2.0))
                    half_src_w = max(1, rgba_src.width // 2)
                    left_src = rgba_src.crop((0, 0, half_src_w, rgba_src.height)).resize((panel_w, h), Image.Resampling.LANCZOS)
                    right_src = rgba_src.crop((half_src_w, 0, rgba_src.width, rgba_src.height)).resize((panel_w, h), Image.Resampling.LANCZOS)
                    canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
                    canvas.alpha_composite(left_src, (0, 0))
                    canvas.alpha_composite(right_src, (w - panel_w, 0))
                else:
                    canvas = rgba_src.resize((w, h), Image.Resampling.LANCZOS)
                out = _apply_opacity(canvas, op)
                return _add_soft_shadow(out, 3, 5, 7, 0.26) if has_shadow else out
        except Exception:
            pass

    # Swatch kain opaque atau template warna solid + lipatan 3D sinusoidal
    if split > 0.01:
        panel_w = max(8, int(w * (1.0 - split) / 2.0))
        tex = _build_tiled_texture(foto_path, panel_w, h, rgb)
        half_pleats = max(2.0, float(pleat_count) / 2.0)
        left_panel = _render_draped_panel(panel_w, h, tex, half_pleats, op, is_vitrase)
        right_panel = left_panel.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        canvas = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        canvas.alpha_composite(left_panel, (0, 0))
        canvas.alpha_composite(right_panel, (w - panel_w, 0))
    else:
        tex = _build_tiled_texture(foto_path, w, h, rgb)
        canvas = _render_draped_panel(w, h, tex, float(pleat_count), op, is_vitrase)

    if has_shadow:
        canvas = _add_soft_shadow(
            canvas,
            offset_x=2,
            offset_y=5,
            blur=max(4, min(12, w // 45)),
            strength=0.18 if is_vitrase else 0.28,
        )
    return canvas


def compose_simulation(room_image: Image.Image, layers: list[dict]) -> Image.Image:
    """Menggabungkan seluruh layer ke atas foto ruangan pada resolusi penuh dan mengembalikan RGB Image."""
    base = room_image.convert("RGBA")
    rw, rh = base.size

    for layer in layers:
        x = int(float(layer.get("x", 0.2)) * rw)
        y = int(float(layer.get("y", 0.1)) * rh)
        w = max(16, int(float(layer.get("w", 0.6)) * rw))
        h = max(16, int(float(layer.get("h", 0.7)) * rh))

        rendered = render_curtain_layer(
            width_px=w,
            height_px=h,
            kategori=layer.get("kategori", "Gorden"),
            foto_path=layer.get("foto_path", ""),
            color_hex=layer.get("color_hex", "#7A8278"),
            pleat_count=int(layer.get("pleat_count", 8)),
            split_open=float(layer.get("split_open", 0.0)),
            opacity=float(layer.get("opacity", 0.96)),
            has_shadow=bool(layer.get("has_shadow", True)),
            nama=layer.get("nama", ""),
        )
        base.alpha_composite(rendered, (x, y))

    return base.convert("RGB")


def export_curtain_animation_gif(
    room_image: Image.Image,
    layers: list[dict],
    dest_path: str,
    max_size: int = 720,
    num_frames: int = 24,
    frame_ms: int = 70,
) -> str:
    """Mengekspor animasi buka-tutup gorden (1 siklus penuh) menjadi file GIF siap kirim WA."""
    import copy

    base = room_image.convert("RGB").copy()
    base.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)

    total = max(12, int(num_frames))
    frames: list[Image.Image] = []
    durations: list[int] = []

    for i in range(total):
        phase = (i / float(total)) * 2.0 * math.pi
        # Kurva easing halus: 0.0 (tertutup) -> 1.0 (terbuka penuh) -> 0.0 (tertutup)
        ease = 0.5 - 0.5 * math.cos(phase)
        split_val = round(0.68 * ease, 3)

        frame_layers = copy.deepcopy(layers)
        for lyr in frame_layers:
            if str(lyr.get("kategori", "")).strip().capitalize() == "Gorden":
                orig_pleat = int(lyr.get("pleat_count", 8))
                lyr["split_open"] = split_val
                # Sedikit memadatkan lipatan kain saat gorden ditarik terbuka
                lyr["pleat_count"] = max(4, int(round(orig_pleat + ease * 3)))

        comp = compose_simulation(base, frame_layers)
        frames.append(comp.convert("P", palette=Image.Palette.ADAPTIVE, colors=128))

        # Beri jeda sedikit di posisi tertutup awal dan terbuka penuh
        if i == 0 or i == total // 2:
            durations.append(frame_ms * 5)
        else:
            durations.append(frame_ms)

    os.makedirs(os.path.dirname(os.path.abspath(dest_path)), exist_ok=True)
    frames[0].save(
        dest_path,
        format="GIF",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    return dest_path
