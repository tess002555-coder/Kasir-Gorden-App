"""
ai_photo_service.py
───────────────────
Layanan opsional render foto pemasangan gorden fotorealistis menggunakan Gemini REST API.
Berjalan sepenuhnya opsional — hanya dipanggil saat pengguna menekan tombol Render AI
dan telah mengisi Gemini API Key di halaman Pengaturan.
"""

import base64
import io
import os
import requests
from PIL import Image


def _encode_image_jpeg_b64(img: Image.Image, max_size: int = 1280, quality: int = 88) -> str:
    """Mengubah ukuran gambar agar hemat bandwidth lalu encode ke JPEG base64."""
    work = img.convert("RGB").copy()
    work.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    work.save(buf, format="JPEG", quality=quality)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def render_with_gemini_ai(
    room_image: Image.Image,
    draft_image: Image.Image,
    layer_summaries: list[dict],
    extra_notes: str = "",
    api_key: str = "",
    model: str = "gemini-2.5-flash-image",
) -> Image.Image:
    """Mengirim foto ruangan + panduan posisi draft ke Gemini untuk hasil pemasangan realistis."""
    key = (api_key or "").strip()
    if not key:
        raise ValueError("Gemini API Key belum diatur di menu Pengaturan.")

    model_name = (model or "").strip() or "gemini-2.5-flash-image"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"

    specs_lines = []
    swatch_parts = []
    added_swatches = set()

    for idx, layer in enumerate(layer_summaries, 1):
        nama = layer.get("nama", "Barang")
        kat = layer.get("kategori", "Gorden")
        warna = layer.get("color_hex", "")
        split_pct = int(float(layer.get("split_open", 0.0)) * 100)
        specs_lines.append(
            f"{idx}. {kat}: {nama} (warna utama {warna}, bukaan tengah {split_pct}%)"
        )
        foto = (layer.get("foto_path") or "").strip()
        if foto and os.path.exists(foto) and foto not in added_swatches and len(swatch_parts) < 2:
            try:
                swatch_img = Image.open(foto)
                swatch_parts.append(
                    {
                        "inlineData": {
                            "mimeType": "image/jpeg",
                            "data": _encode_image_jpeg_b64(swatch_img, max_size=512, quality=85),
                        }
                    }
                )
                added_swatches.add(foto)
            except Exception:
                pass

    specs_text = "\n".join(specs_lines) if specs_lines else "Gorden kain polos rapi."
    notes_text = f"\nCatatan tambahan klien: {extra_notes.strip()}" if (extra_notes or "").strip() else ""

    prompt = (
        "Anda adalah visualisator interior profesional toko gorden. "
        "Gambar pertama adalah foto ruangan asli milik klien. "
        "Gambar kedua adalah panduan kasar posisi dan ukuran pemasangan gorden/vitrase/rel. "
        "Jika ada gambar tambahan, itu adalah contoh bahan/motif kain yang dipilih klien.\n\n"
        "Tugas: Edit foto ruangan asli agar gorden/vitrase/batangan terpasang secara FOTOREALISTIS "
        "mengikuti posisi, lebar, dan tinggi pada gambar panduan.\n"
        "Pertahankan dinding, plafon, lantai, furnitur, pencahayaan ruangan, dan sudut kamera asli tetap identik.\n"
        "Pastikan lipatan kain alami, jatuhnya gravitasi nyata, bayangan realistis, dan pencahayaan menyatu dengan ruangan.\n\n"
        f"Daftar barang yang dipasang:\n{specs_text}{notes_text}\n\n"
        "Keluarkan hanya satu gambar hasil akhir yang sudah terpasang rapi tanpa teks atau watermark."
    )

    parts = [
        {"text": prompt},
        {
            "inlineData": {
                "mimeType": "image/jpeg",
                "data": _encode_image_jpeg_b64(room_image, max_size=1280),
            }
        },
        {
            "inlineData": {
                "mimeType": "image/jpeg",
                "data": _encode_image_jpeg_b64(draft_image, max_size=1280),
            }
        },
        *swatch_parts,
    ]

    payload = {
        "contents": [{"parts": parts}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }

    try:
        resp = requests.post(
            url,
            params={"key": key},
            json=payload,
            timeout=90,
        )
    except requests.RequestException as ex:
        raise RuntimeError(f"Koneksi ke Gemini API gagal: {ex}") from ex

    if resp.status_code != 200:
        detail = ""
        try:
            err_json = resp.json()
            detail = err_json.get("error", {}).get("message", "")
        except Exception:
            detail = resp.text[:300]
        raise RuntimeError(f"Gemini API error ({resp.status_code}): {detail or 'Permintaan ditolak.'}")

    data = resp.json()
    candidates = data.get("candidates") or []
    for cand in candidates:
        content = cand.get("content") or {}
        for part in content.get("parts") or []:
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                raw_bytes = base64.b64decode(inline["data"])
                return Image.open(io.BytesIO(raw_bytes)).convert("RGB")

    raise RuntimeError("Gemini API tidak mengembalikan gambar hasil. Coba periksa nama model atau prompt.")
