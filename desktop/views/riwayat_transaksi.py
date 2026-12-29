import base64
from datetime import datetime
import html
import io
import os
from PIL import Image
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QCursor
from PyQt6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from database.db import (
    ambil_detail_ruangan,
    ambil_foto_pesanan,
    ambil_semua_pesanan,
    ambil_toko_settings,
    get_connection,
    hapus_pesanan_by_id,
)
from utils.theme import theme_manager


def _parse_pair(raw: str, first_key: str, second_key: str) -> tuple[str, str]:
    """Memisahkan teks gabungan seperti 'Gorden: X | Vitrase: Y' menjadi (X, Y)."""
    text = (raw or "").strip()
    if not text:
        return "-", "-"
    if "|" not in text:
        return text, "-"
    parts = [p.strip() for p in text.split("|", 1)]
    first = parts[0].split(":", 1)[1].strip() if parts[0].startswith(f"{first_key}:") else parts[0]
    second = parts[1].split(":", 1)[1].strip() if parts[1].startswith(f"{second_key}:") else parts[1]
    return first or "-", second or "-"


def _format_rp(val: int) -> str:
    return f"Rp {int(val):,}".replace(",", ".")


class DetailRuanganDialog(QDialog):
    """Dialog nota detail ruangan yang mengikuti tema Terang/Gelap aktif."""

    def __init__(self, id_pesanan, nama_pembeli, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Detail Pesanan #{id_pesanan} — {nama_pembeli}")
        self.setMinimumSize(780, 620)
        self.resize(820, 660)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        hdr = QVBoxLayout()
        hdr.setSpacing(2)
        lbl_judul = QLabel("Nota Detail Pesanan")
        lbl_judul.setProperty("role", "pageTitle")
        lbl_sub = QLabel(f"Pelanggan: {nama_pembeli}  ·  ID #{id_pesanan}")
        lbl_sub.setProperty("role", "pageSubtitle")
        hdr.addWidget(lbl_judul)
        hdr.addWidget(lbl_sub)
        layout.addLayout(hdr)

        self.txt_detail = QTextEdit()
        self.txt_detail.setReadOnly(True)
        self.txt_detail.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.txt_detail, 1)

        btn_row = QHBoxLayout()
        btn_row.addStretch()
        btn_tutup = QPushButton("Tutup")
        btn_tutup.setProperty("variant", "secondary")
        btn_tutup.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_tutup.setMinimumWidth(110)
        btn_tutup.setMinimumHeight(36)
        btn_tutup.clicked.connect(self.accept)
        btn_row.addWidget(btn_tutup)
        layout.addLayout(btn_row)

        self.muat_detail_dari_db(id_pesanan)

    def muat_detail_dari_db(self, id_pesanan):
        t = theme_manager.tokens()
        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT total_bayar, tanggal, no_hp, alamat FROM pesanan WHERE id = ?",
                (id_pesanan,),
            )
            row_p = cursor.fetchone()
            conn.close()
            conn = None

            total_bayar = int(row_p[0]) if row_p and row_p[0] is not None else 0
            tanggal = str(row_p[1]) if row_p and row_p[1] else "-"
            no_hp = str(row_p[2]) if row_p and row_p[2] else "-"
            alamat = str(row_p[3]) if row_p and row_p[3] else "-"
            total_rp = _format_rp(total_bayar)

            ruangan_list = ambil_detail_ruangan(id_pesanan)
            toko = ambil_toko_settings()
            esc = html.escape

            if not ruangan_list:
                self.txt_detail.setHtml(
                    f"<p style='color: {t['danger']}; font-weight: 600;'>"
                    "Tidak ada rincian ruangan untuk pesanan ini.</p>"
                )
                return

            html_output = f"""
            <style>
                body {{
                    font-family: 'Segoe UI', Arial, sans-serif;
                    color: {t['text_primary']};
                    background-color: {t['bg_card']};
                }}
                .meta-table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin-bottom: 14px;
                }}
                .meta-table td {{
                    padding: 4px 2px;
                    font-size: 12px;
                    color: {t['text_secondary']};
                    vertical-align: top;
                }}
                .table-gorden {{
                    width: 100%;
                    border-collapse: collapse;
                    background-color: {t['bg_card']};
                }}
                .table-gorden th, .table-gorden td {{
                    border: 1px solid {t['border']};
                    padding: 8px 10px;
                    font-size: 12px;
                    text-align: left;
                    vertical-align: middle;
                }}
                .table-gorden th {{
                    background-color: {t['bg_subtle']};
                    color: {t['text_secondary']};
                    font-weight: 600;
                }}
                .row-room td {{
                    background-color: {t['bg_active_nav']};
                    color: {t['accent_soft_text']};
                    font-weight: 600;
                    font-size: 13px;
                }}
                .item-name {{
                    font-weight: 600;
                    color: {t['text_primary']};
                }}
                .muted {{
                    color: {t['text_muted']};
                }}
                .total-box {{
                    width: 100%;
                    border-collapse: collapse;
                    background-color: {t['bg_subtle']};
                    margin-top: 16px;
                }}
                .total-box td {{
                    border: 1px solid {t['border']};
                    padding: 12px 14px;
                    font-size: 13px;
                    font-weight: 700;
                }}
            </style>
            """

            if toko["nama_toko"] or toko["alamat"] or toko["kontak"]:
                store_lines = []
                if toko["nama_toko"]:
                    store_lines.append(
                        f"<div style='font-size: 15px; font-weight: 700; color: {t['text_primary']};'>"
                        f"{esc(toko['nama_toko'])}</div>"
                    )
                sub_parts = [p for p in (toko["alamat"], toko["kontak"]) if p]
                if sub_parts:
                    store_lines.append(
                        f"<div style='font-size: 12px; color: {t['text_secondary']};'>"
                        f"{esc(' · '.join(sub_parts))}</div>"
                    )
                html_output += (
                    f"<div style='padding-bottom: 10px; margin-bottom: 12px; "
                    f"border-bottom: 1px solid {t['border']};'>{''.join(store_lines)}</div>"
                )

            html_output += f"""
            <table class="meta-table">
                <tr>
                    <td width="16%"><b>Tanggal</b></td>
                    <td width="34%">{esc(tanggal)}</td>
                    <td width="16%"><b>No. HP / WA</b></td>
                    <td width="34%">{esc(no_hp)}</td>
                </tr>
                <tr>
                    <td><b>Alamat</b></td>
                    <td colspan="3">{esc(alamat)}</td>
                </tr>
            </table>
            """

            total_ruangan = len(ruangan_list)
            for idx, r in enumerate(ruangan_list, 1):
                nama_ruang = r[0] if r[0] else f"Ruangan {idx}"
                g_L, g_T, g_tipe = (r[1] or 0.0), (r[2] or 0.0), (r[3] or "-")
                v_L, v_T, v_tipe = (r[4] or 0.0), (r[5] or 0.0), (r[6] or "-")
                batang_raw, renda, ring, hook_tali_raw = (
                    (r[7] or "-"),
                    (r[8] or "-"),
                    (r[9] or "-"),
                    (r[10] or "-"),
                )

                batang_gorden, batang_vitrase = _parse_pair(batang_raw, "Gorden", "Vitrase")
                tali_val, hook_val = _parse_pair(hook_tali_raw, "Tali", "Hook")

                jenis_gorden = g_tipe
                warna_gorden = "-"
                if " - " in g_tipe:
                    parts = g_tipe.split(" - ", 1)
                    jenis_gorden = parts[0]
                    warna_gorden = parts[1]

                ukuran_gorden = f"{g_L}m &times; {g_T}m" if (g_L or g_T) else "-"
                ukuran_vitrase = f"{v_L}m &times; {v_T}m" if (v_L or v_T) else "-"

                html_output += f"""
                <table class="table-gorden" cellspacing="0" cellpadding="0">
                    <tr class="row-room">
                        <td colspan="4">{esc(nama_ruang)}</td>
                    </tr>
                    <tr>
                        <th width="24%">Komponen</th>
                        <th width="20%">Ukuran (L &times; T)</th>
                        <th width="40%">Bahan / Jenis</th>
                        <th width="16%" style="text-align: center;">Warna</th>
                    </tr>
                    <tr>
                        <td class="item-name">Gorden</td>
                        <td>{ukuran_gorden}</td>
                        <td>{esc(jenis_gorden)}</td>
                        <td style="text-align: center;">{esc(warna_gorden)}</td>
                    </tr>
                    <tr>
                        <td class="item-name">Batang Gorden</td>
                        <td class="muted">-</td>
                        <td>{esc(batang_gorden)}</td>
                        <td class="muted" style="text-align: center;">-</td>
                    </tr>
                    <tr>
                        <td class="item-name">Vitrase</td>
                        <td>{ukuran_vitrase}</td>
                        <td>{esc(v_tipe)}</td>
                        <td class="muted" style="text-align: center;">-</td>
                    </tr>
                    <tr>
                        <td class="item-name">Batang Vitrase</td>
                        <td class="muted">-</td>
                        <td>{esc(batang_vitrase)}</td>
                        <td class="muted" style="text-align: center;">-</td>
                    </tr>
                    <tr>
                        <td class="item-name">Renda / Poni</td>
                        <td class="muted">-</td>
                        <td>{esc(renda)}</td>
                        <td class="muted" style="text-align: center;">-</td>
                    </tr>
                    <tr>
                        <td class="item-name">Ring</td>
                        <td class="muted">-</td>
                        <td>{esc(ring)}</td>
                        <td class="muted" style="text-align: center;">-</td>
                    </tr>
                    <tr>
                        <td class="item-name">Tali Gorden</td>
                        <td class="muted">-</td>
                        <td>{esc(tali_val)}</td>
                        <td class="muted" style="text-align: center;">-</td>
                    </tr>
                    <tr>
                        <td class="item-name">Hook / Kaitan</td>
                        <td class="muted">-</td>
                        <td>{esc(hook_val)}</td>
                        <td class="muted" style="text-align: center;">-</td>
                    </tr>
                </table>
                """
                if idx < total_ruangan:
                    html_output += (
                        f'<div style="border-top: 1px dashed {t["border_strong"]}; '
                        'margin: 16px 0;">&nbsp;</div>'
                    )

            html_output += f"""
            <div style="margin-top: 14px;">&nbsp;</div>
            <table width="100%" cellspacing="0" cellpadding="0" border="1" bordercolor="{t['border']}"
                   style="border-collapse: collapse; background-color: {t['bg_subtle']};">
                <tr>
                    <td width="65%" style="background-color: {t['bg_subtle']}; color: {t['text_secondary']};
                        padding: 12px 14px; font-size: 13px; font-weight: 700; border: 1px solid {t['border']};">
                        TOTAL NOTA KESELURUHAN ({total_ruangan} Ruangan)
                    </td>
                    <td width="35%" align="right" style="background-color: {t['bg_subtle']}; color: {t['money']};
                        padding: 12px 14px; font-size: 15px; font-weight: 700; border: 1px solid {t['border']};">
                        {total_rp}
                    </td>
                </tr>
            </table>
            """

            if toko["footer_nota"]:
                footer_html = esc(toko["footer_nota"]).replace("\n", "<br>")
                html_output += (
                    f"<p style='margin-top: 14px; font-size: 11px; color: {t['text_muted']}; "
                    f"text-align: center;'>{footer_html}</p>"
                )

            # Lampiran Foto Simulasi yang ditautkan ke pesanan
            foto_list = ambil_foto_pesanan(id_pesanan)
            valid_fotos = [f for f in foto_list if f[2] and os.path.exists(f[2])]
            if valid_fotos:
                html_output += (
                    f"<div style='border-top: 1px solid {t['border']}; margin: 18px 0 10px 0;'>&nbsp;</div>"
                    f"<div style='font-size: 13px; font-weight: 700; color: {t['text_primary']}; margin-bottom: 8px;'>"
                    f"Lampiran Simulasi Foto ({len(valid_fotos)})</div>"
                )
                for _fid, judul_f, path_f, mode_f, tgl_f in valid_fotos:
                    try:
                        img = Image.open(path_f).convert("RGB")
                        img.thumbnail((560, 400), Image.Resampling.LANCZOS)
                        buf = io.BytesIO()
                        img.save(buf, format="JPEG", quality=82)
                        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                        mode_lbl = "Render AI" if mode_f == "ai" else "Editor Offline"
                        html_output += (
                            f"<table width='100%' cellspacing='0' cellpadding='0' border='1' "
                            f"bordercolor='{t['border']}' style='border-collapse: collapse; margin-bottom: 12px;'>"
                            f"<tr><td style='background-color: {t['bg_subtle']}; padding: 8px 12px; "
                            f"font-size: 12px; font-weight: 600; color: {t['text_primary']};'>"
                            f"{esc(judul_f or 'Simulasi')} "
                            f"<span style='color: {t['text_muted']}; font-weight: 400;'>"
                            f"({mode_lbl} &middot; {esc(str(tgl_f or ''))})</span></td></tr>"
                            f"<tr><td align='center' style='background-color: {t['bg_card']}; padding: 12px;'>"
                            f"<img src='data:image/jpeg;base64,{b64}' width='460' />"
                            f"</td></tr></table>"
                        )
                    except Exception:
                        pass

            self.txt_detail.setHtml(html_output)
        except Exception as e:
            self.txt_detail.setHtml(
                f"<p style='color: {t['danger']};'>Gagal memuat detail dari database:<br>"
                f"{html.escape(str(e))}</p>"
            )
        finally:
            if conn:
                conn.close()


class RiwayatTransaksi(QWidget):
    """Halaman riwayat transaksi dengan 3 kartu ringkasan dan pencarian."""

    def __init__(self):
        super().__init__()
        layout_utama = QVBoxLayout(self)
        layout_utama.setContentsMargins(28, 24, 28, 24)
        layout_utama.setSpacing(16)

        # --- Header ---
        header_row = QHBoxLayout()
        header_text = QVBoxLayout()
        header_text.setSpacing(3)
        judul = QLabel("Riwayat Transaksi")
        judul.setProperty("role", "pageTitle")
        sub_judul = QLabel("Daftar seluruh pesanan tersimpan beserta ringkasan penjualan.")
        sub_judul.setProperty("role", "pageSubtitle")
        header_text.addWidget(judul)
        header_text.addWidget(sub_judul)

        self.btn_refresh = QPushButton("Muat Ulang")
        self.btn_refresh.setProperty("variant", "secondary")
        self.btn_refresh.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_refresh.setMinimumHeight(36)
        self.btn_refresh.clicked.connect(self.muat_data_ke_tabel)

        header_row.addLayout(header_text)
        header_row.addStretch()
        header_row.addWidget(self.btn_refresh, alignment=Qt.AlignmentFlag.AlignBottom)
        layout_utama.addLayout(header_row)

        # --- 3 Kartu Ringkasan ---
        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)

        def _stat_card(label: str, value_role: str = "statValue") -> tuple[QFrame, QLabel]:
            card = QFrame()
            card.setProperty("card", "true")
            v = QVBoxLayout(card)
            v.setContentsMargins(18, 14, 18, 14)
            v.setSpacing(4)
            lbl_l = QLabel(label)
            lbl_l.setProperty("role", "statLabel")
            lbl_v = QLabel("0")
            lbl_v.setProperty("role", value_role)
            v.addWidget(lbl_l)
            v.addWidget(lbl_v)
            return card, lbl_v

        card_total, self.lbl_stat_total = _stat_card("Total Pesanan", "statValue")
        card_today, self.lbl_stat_today = _stat_card("Pesanan Hari Ini", "statValue")
        card_omzet, self.lbl_stat_omzet = _stat_card("Total Omzet", "statValueMoney")

        stats_row.addWidget(card_total, 1)
        stats_row.addWidget(card_today, 1)
        stats_row.addWidget(card_omzet, 2)
        layout_utama.addLayout(stats_row)

        # --- Toolbar Pencarian & Aksi ---
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.input_cari = QLineEdit()
        self.input_cari.setPlaceholderText("Cari nama pembeli...")
        self.input_cari.setMinimumHeight(34)
        self.input_cari.setMaximumWidth(300)
        self.input_cari.textChanged.connect(self.muat_data_ke_tabel)

        self.btn_detail = QPushButton("Lihat Detail")
        self.btn_detail.setProperty("variant", "secondary")
        self.btn_detail.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_detail.setMinimumHeight(34)
        self.btn_detail.clicked.connect(self._lihat_baris_terpilih)

        self.btn_hapus = QPushButton("Hapus")
        self.btn_hapus.setProperty("variant", "dangerSoft")
        self.btn_hapus.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_hapus.setMinimumHeight(34)
        self.btn_hapus.clicked.connect(self._hapus_baris_terpilih)

        toolbar.addWidget(self.input_cari)
        toolbar.addStretch()
        toolbar.addWidget(self.btn_detail)
        toolbar.addWidget(self.btn_hapus)
        layout_utama.addLayout(toolbar)

        # --- Tabel Riwayat ---
        self.tabel = QTableWidget()
        self.tabel.setColumnCount(6)
        self.tabel.setHorizontalHeaderLabels([
            "ID", "Tanggal", "Nama Pembeli", "No. HP / WA", "Alamat Pengiriman", "Total Nota"
        ])
        self.tabel.setAlternatingRowColors(True)
        self.tabel.setShowGrid(False)
        self.tabel.verticalHeader().setVisible(False)
        self.tabel.verticalHeader().setDefaultSectionSize(38)
        self.tabel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabel.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabel.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabel.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        self.tabel.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabel.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabel.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabel.cellDoubleClicked.connect(self.buka_detail_ruangan)
        self.tabel.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabel.customContextMenuRequested.connect(self.buka_menu_klik_kanan)

        layout_utama.addWidget(self.tabel, 1)

        hint = QLabel("Klik 2x pada baris atau gunakan tombol Lihat Detail untuk membuka nota ruangan.")
        hint.setProperty("role", "muted")
        layout_utama.addWidget(hint)

        self.muat_data_ke_tabel()

    def muat_data_transaksi(self):
        self.muat_data_ke_tabel()

    def _perbarui_ringkasan(self):
        try:
            semua = ambil_semua_pesanan("")
            total_pesanan = len(semua)
            total_omzet = 0
            hari_ini = datetime.now().strftime("%Y-%m-%d")
            jumlah_hari_ini = 0
            for data in semua:
                tgl = str(data[1] or "")
                if tgl.startswith(hari_ini):
                    jumlah_hari_ini += 1
                try:
                    total_omzet += int(data[5]) if data[5] is not None else 0
                except (ValueError, TypeError):
                    pass
            self.lbl_stat_total.setText(str(total_pesanan))
            self.lbl_stat_today.setText(str(jumlah_hari_ini))
            self.lbl_stat_omzet.setText(_format_rp(total_omzet))
        except Exception as e:
            print(f"Error ringkasan riwayat: {e}")

    def muat_data_ke_tabel(self):
        self.tabel.setRowCount(0)
        self._perbarui_ringkasan()
        try:
            search = self.input_cari.text().strip() if hasattr(self, "input_cari") else ""
            semua_pesanan = ambil_semua_pesanan(search)
            for row_idx, data in enumerate(semua_pesanan):
                self.tabel.insertRow(row_idx)
                id_pesanan = str(data[0])
                tanggal = str(data[1]) if data[1] else ""
                nama = str(data[2]) if data[2] else ""
                hp = str(data[3]) if data[3] else ""
                alamat = str(data[4]) if data[4] else ""

                try:
                    total_val = int(data[5]) if data[5] is not None else 0
                except (ValueError, TypeError):
                    total_val = 0
                total_rp = _format_rp(total_val)

                item_id = QTableWidgetItem(id_pesanan)
                item_id.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item_tgl = QTableWidgetItem(tanggal)
                item_tgl.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item_nama = QTableWidgetItem(nama)
                item_hp = QTableWidgetItem(hp)
                item_hp.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item_alamat = QTableWidgetItem(alamat)
                item_harga = QTableWidgetItem(total_rp)
                item_harga.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                self.tabel.setItem(row_idx, 0, item_id)
                self.tabel.setItem(row_idx, 1, item_tgl)
                self.tabel.setItem(row_idx, 2, item_nama)
                self.tabel.setItem(row_idx, 3, item_hp)
                self.tabel.setItem(row_idx, 4, item_alamat)
                self.tabel.setItem(row_idx, 5, item_harga)
        except Exception as e:
            print(f"Error Muat Tabel Riwayat: {str(e)}")

    def _lihat_baris_terpilih(self):
        row = self.tabel.currentRow()
        if row < 0:
            QMessageBox.information(self, "Pilih Baris", "Pilih salah satu pesanan terlebih dahulu.")
            return
        self.buka_detail_ruangan(row, 0)

    def _hapus_baris_terpilih(self):
        row = self.tabel.currentRow()
        if row < 0:
            QMessageBox.information(self, "Pilih Baris", "Pilih salah satu pesanan terlebih dahulu.")
            return
        id_pesanan = int(self.tabel.item(row, 0).text())
        nama_pembeli = self.tabel.item(row, 2).text()
        self.proses_hapus_pesanan(id_pesanan, nama_pembeli)

    def buka_detail_ruangan(self, row, column):
        try:
            id_pesanan = int(self.tabel.item(row, 0).text())
            nama_pembeli = self.tabel.item(row, 2).text()
            dialog = DetailRuanganDialog(id_pesanan, nama_pembeli, self)
            dialog.exec()
        except Exception as e:
            print(f"Error Buka Detail: {str(e)}")

    def buka_menu_klik_kanan(self, posisi: QPoint):
        item_diklik = self.tabel.itemAt(posisi)
        if not item_diklik:
            return

        index_baris = item_diklik.row()
        self.tabel.selectRow(index_baris)

        try:
            id_pesanan = int(self.tabel.item(index_baris, 0).text())
            nama_pembeli = self.tabel.item(index_baris, 2).text()
        except Exception:
            return

        menu = QMenu(self)
        aksi_lihat = menu.addAction("Lihat Detail Ruangan")
        aksi_hapus = menu.addAction("Hapus Transaksi")
        aksi_terpilih = menu.exec(QCursor.pos())

        if aksi_terpilih == aksi_lihat:
            self.buka_detail_ruangan(index_baris, 0)
        elif aksi_terpilih == aksi_hapus:
            self.proses_hapus_pesanan(id_pesanan, nama_pembeli)

    def proses_hapus_pesanan(self, id_pesanan, nama):
        tanya = QMessageBox.question(
            self,
            "Konfirmasi Hapus",
            f"Hapus pesanan ID #{id_pesanan} atas nama '{nama}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if tanya == QMessageBox.StandardButton.Yes:
            if hapus_pesanan_by_id(id_pesanan):
                self.muat_data_ke_tabel()
                QMessageBox.information(self, "Berhasil", "Pesanan berhasil dihapus.")
            else:
                QMessageBox.critical(self, "Gagal", "Gagal menghapus pesanan dari database.")


BoxRiwayatTransaksi = RiwayatTransaksi
Ui_RiwayatTransaksi = RiwayatTransaksi
