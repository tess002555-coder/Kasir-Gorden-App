"""
ai_photo_service.py
───────────────────
Layanan opsional render foto pemasangan gorden fotorealistis menggunakan Gemini REST API.
Mendukung:
  - Google AI Studio key (AIza...) -> generativelanguage.googleapis.com
  - Vertex AI Express / Google Cloud key (AQ....) -> aiplatform.googleapis.com dengan fallback
    ke generativelanguage.googleapis.com bila Vertex AI API belum aktif (403).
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


def _format_api_error(status_code: int, raw_text: str) -> str:
    """Mengubah error API Google menjadi pesan bahasa Indonesia yang ringkas & jelas."""
    detail = ""
    try:
        import json
        err_json = json.loads(raw_text)
        detail = err_json.get("error", {}).get("message", "")
    except Exception:
        detail = (raw_text or "")[:300]

    if status_code == 429:
        return (
            "Kuota gambar Gemini habis / limit Free Tier = 0 (Error 429).\n\n"
            "Solusi:\n"
            "1. Aktifkan Billing (Pay-as-you-go) di Google AI Studio → Usage & Billing "
            "(https://aistudio.google.com/apikey), ATAU\n"
            "2. Jika memakai kunci Google Cloud / Vertex (AQ.), aktifkan Vertex AI API "
            "(aiplatform.googleapis.com) pada project Anda.\n\n"
            "Sementara itu, Editor Offline dan Animasi Buka-Tutup Gorden tetap bisa digunakan gratis."
        )
    if status_code == 403:
        return (
            "Akses ditolak atau API belum aktif pada project (Error 403).\n"
            f"Detail: {detail or 'Periksa izin API Key dan pastikan API aktif.'}"
        )
    if status_code == 404:
        return (
            "Model gambar tidak ditemukan (Error 404).\n"
            "Periksa kembali nama Model Gambar di menu Pengaturan (misal: gemini-2.5-flash-image)."
        )
    return f"Gemini API error ({status_code}): {detail or 'Permintaan ditolak.'}"


def _send_generate_content(api_key: str, model_name: str, payload: dict, timeout: int = 90) -> requests.Response:
    """Mengirim request ke Vertex AI Express (bila key 'AQ.') atau AI Studio."""
    headers = {"Content-Type": "application/json", "x-goog-api-key": api_key}
    genlang_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"

    if api_key.startswith("AQ."):
        vertex_url = f"https://aiplatform.googleapis.com/v1/publishers/google/models/{model_name}:generateContent"
        try:
            resp = requests.post(vertex_url, headers=headers, json=payload, timeout=timeout)
            if resp.status_code != 403:
                return resp
            # Fallback ke generativelanguage API jika Vertex AI belum aktif pada project
        except requests.RequestException:
            pass

    return requests.post(genlang_url, headers=headers, json=payload, timeout=timeout)


def test_ai_connection(api_key: str, model: str = "gemini-2.5-flash-image") -> tuple[bool, str]:
    """Menguji apakah API Key & model gambar aktif serta memiliki kuota."""
    key = (api_key or "").strip()
    if not key:
        return False, "Gemini API Key belum diisi."

    model_name = (model or "").strip() or "gemini-2.5-flash-image"
    payload = {
        "contents": [{"role": "user", "parts": [{"text": "Generate a tiny solid white square image."}]}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }
    try:
        resp = _send_generate_content(key, model_name, payload, timeout=30)
    except requests.RequestException as ex:
        return False, f"Gagal terhubung ke server Google: {ex}"

    if resp.status_code == 200:
        has_img = ("inlineData" in resp.text) or ("inline_data" in resp.text)
        if has_img:
            return True, f"Koneksi berhasil! Model '{model_name}' siap digunakan untuk Render AI."
        return True, f"Koneksi terhubung, tetapi model '{model_name}' tidak mengembalikan gambar."

    return False, _format_api_error(resp.status_code, resp.text)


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
        "Pastikan lipatan kain alami, jatuhnya gravitasi nyata, bayangan realistis, dan pencahayaan menyatu dengan ruangan. "
        "Abaikan watermark, logo, atau latar putih pada gambar referensi barang.\n\n"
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
        "contents": [{"role": "user", "parts": parts}],
        "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
    }

    try:
        resp = _send_generate_content(key, model_name, payload, timeout=90)
    except requests.RequestException as ex:
        raise RuntimeError(f"Koneksi ke Gemini API gagal: {ex}") from ex

    if resp.status_code != 200:
        raise RuntimeError(_format_api_error(resp.status_code, resp.text))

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
