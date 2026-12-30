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
from datetime import datetime
import io
import os
import re
import requests
from PIL import Image

GEMINI_WEB_URL = "https://gemini.google.com/app"


def _safe_slug(text: str, max_len: int = 36) -> str:
    """Membuat nama file aman dari teks nama produk."""
    return re.sub(r"[^a-zA-Z0-9_-]+", "_", (text or "").strip()).strip("_").lower()[:max_len] or "produk"


def build_curtain_prompt(
    layer_summaries: list[dict],
    extra_notes: str = "",
    file_manifest: list[tuple[str, str]] | None = None,
) -> str:
    """Menyusun prompt pemasangan gorden terstruktur untuk Gemini API maupun Gemini Web."""
    specs_lines = []
    for idx, layer in enumerate(layer_summaries, 1):
        nama = (layer.get("nama") or "Barang").strip()
        kat = (layer.get("kategori") or "Gorden").strip()
        kat_cap = kat.capitalize()
        warna = (layer.get("color_hex") or "").strip()
        split_pct = int(round(float(layer.get("split_open", 0.0)) * 100))
        pleat_count = int(layer.get("pleat_count", 8))
        opacity_pct = int(round(float(layer.get("opacity", 0.96)) * 100))

        details = []
        if warna:
            details.append(f"warna utama {warna}")
        if kat_cap in ("Gorden", "Vitrase"):
            details.append(f"sekitar {pleat_count} lipatan")
            details.append(f"bukaan tengah {split_pct}%")
        else:
            details.append(f"bukaan tengah {split_pct}%")
        if kat_cap == "Vitrase":
            details.append(f"transparansi/opasitas {opacity_pct}%")

        detail_str = ", ".join(details)
        specs_lines.append(f"{idx}. {kat_cap}: {nama} ({detail_str})")

    specs_text = "\n".join(specs_lines) if specs_lines else "1. Gorden kain polos rapi."
    notes_text = f"\nCatatan tambahan klien: {extra_notes.strip()}" if (extra_notes or "").strip() else ""

    if file_manifest:
        manifest_lines = [f"- {fname}: {role}" for fname, role in file_manifest]
        image_guide = "Panduan file gambar yang dilampirkan:\n" + "\n".join(manifest_lines)
    else:
        image_guide = (
            "Gambar pertama adalah foto ruangan asli milik klien. "
            "Gambar kedua adalah panduan kasar posisi dan ukuran pemasangan gorden/vitrase/rel. "
            "Jika ada gambar tambahan, itu adalah contoh bahan/motif kain atau produk yang dipilih klien."
        )

    return (
        "Anda adalah visualisator interior profesional toko gorden. "
        f"{image_guide}\n\n"
        "Tugas: Edit foto ruangan asli agar gorden, vitrase, batangan, atau aksesoris terpasang secara "
        "FOTOREALISTIS mengikuti posisi, lebar, dan tinggi pada gambar panduan posisi, serta meniru "
        "tekstur, motif, dan model dari foto referensi produk.\n"
        "Pertahankan dinding, plafon, lantai, kusen jendela, furnitur, pencahayaan ruangan, dan sudut "
        "kamera asli tetap identik.\n"
        "Abaikan watermark, logo toko, teks katalog, atau latar putih studio pada foto referensi barang.\n"
        "Pastikan lipatan kain alami mengikuti gravitasi nyata, bayangan lembut realistis, dan pencahayaan "
        "menyatu dengan ruangan.\n\n"
        f"Daftar barang yang dipasang:\n{specs_text}{notes_text}\n\n"
        "Keluarkan hanya satu gambar hasil akhir yang sudah terpasang rapi tanpa teks atau watermark."
    )


def export_gemini_prompt_bundle(
    room_image: Image.Image,
    draft_image: Image.Image | None,
    layer_summaries: list[dict],
    extra_notes: str = "",
    output_root: str = "",
) -> dict:
    """Menyiapkan folder paket berisi foto ruangan, panduan posisi, foto referensi, dan PROMPT_GEMINI.txt."""
    if not output_root:
        desktop_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        output_root = os.path.join(desktop_dir, "assets", "gemini_paket")
    os.makedirs(output_root, exist_ok=True)

    base_name = f"paket_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    folder_path = os.path.join(output_root, base_name)
    suffix = 1
    while os.path.exists(folder_path):
        folder_path = os.path.join(output_root, f"{base_name}_{suffix}")
        suffix += 1
    os.makedirs(folder_path, exist_ok=True)

    image_files: list[str] = []
    file_manifest: list[tuple[str, str]] = []

    def _save_jpeg(img: Image.Image, filename: str, max_size: int, quality: int) -> str:
        work = img.convert("RGB").copy()
        work.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
        dest = os.path.join(folder_path, filename)
        work.save(dest, format="JPEG", quality=quality)
        image_files.append(dest)
        return dest

    room_name = "01_foto_ruangan_asli.jpg"
    _save_jpeg(room_image, room_name, max_size=1600, quality=92)
    file_manifest.append((room_name, "Foto ruangan/jendela asli klien (pertahankan ruangan tetap identik)"))

    next_idx = 2
    if draft_image is not None:
        draft_name = "02_panduan_posisi.jpg"
        _save_jpeg(draft_image, draft_name, max_size=1600, quality=92)
        file_manifest.append((draft_name, "Panduan kasar posisi dan ukuran pemasangan barang"))
        next_idx = 3

    seen_refs: set[str] = set()
    for layer in layer_summaries:
        foto = (layer.get("foto_path") or "").strip()
        if not foto or not os.path.exists(foto):
            continue
        norm = os.path.normcase(os.path.abspath(foto))
        if norm in seen_refs:
            continue
        kat = (layer.get("kategori") or "Gorden").strip()
        nama = (layer.get("nama") or "Produk").strip()
        ref_filename = f"{next_idx:02d}_referensi_{_safe_slug(nama)}.jpg"
        try:
            with Image.open(foto) as ref_img:
                _save_jpeg(ref_img, ref_filename, max_size=1280, quality=90)
            seen_refs.add(norm)
            file_manifest.append((ref_filename, f"Referensi produk {kat}: {nama}"))
            next_idx += 1
        except Exception:
            continue

    prompt_text = build_curtain_prompt(
        layer_summaries=layer_summaries,
        extra_notes=extra_notes,
        file_manifest=file_manifest,
    )
    prompt_file_path = os.path.join(folder_path, "PROMPT_GEMINI.txt")
    with open(prompt_file_path, "w", encoding="utf-8") as fh:
        fh.write(prompt_text)

    return {
        "folder": folder_path,
        "prompt": prompt_text,
        "image_files": image_files,
        "prompt_file": prompt_file_path,
        "manifest": file_manifest,
    }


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

    swatch_parts = []
    added_swatches = set()

    for layer in layer_summaries:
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

    prompt = build_curtain_prompt(layer_summaries=layer_summaries, extra_notes=extra_notes)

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
