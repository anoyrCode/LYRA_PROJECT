"""Tes jalur tulis LYRA.

Ini satu-satunya kode di proyek yang menulis ke vault. Claude Code tetap
read-only (TOOL_DIPAKAI = ["Read", "Glob", "Grep"]); yang bisa dilakukan
model cuma MENGUSULKAN baris lewat penanda, dan modul inilah yang memutuskan
apakah usulan itu ditulis.

Karena masukannya berasal dari model, tes penolakan di sini sama pentingnya
dengan tes penulisannya.
"""
from pathlib import Path

import pytest

from lyra import catat


# ---------- memisahkan penanda dari jawaban ----------

def test_pisahkan_mengambil_penanda_dan_membersihkan_teks():
    """Penanda tidak boleh ikut terucap — ringkasan ini masuk ke TTS."""
    jawaban = ("Sudah saya catat.\n"
               "[CATAT agenda] - 2026-09-08 14:30 (meeting) Rapat tim")
    bersih, perintah = catat.pisahkan(jawaban)
    assert bersih == "Sudah saya catat."
    assert perintah == [("agenda", "- 2026-09-08 14:30 (meeting) Rapat tim")]


def test_pisahkan_tanpa_penanda_tidak_mengubah_apa_pun():
    bersih, perintah = catat.pisahkan("Jawaban biasa saja.")
    assert bersih == "Jawaban biasa saja."
    assert perintah == []


def test_pisahkan_membuang_jenis_tak_dikenal():
    """Model bisa mengarang jenis. Yang tidak dikenal dibuang bersama
    barisnya, bukan ditebak maksudnya."""
    bersih, perintah = catat.pisahkan("Beres.\n[CATAT rahasia] - apa pun")
    assert perintah == []
    assert bersih == "Beres."


def test_pisahkan_menerima_beberapa_penanda():
    jawaban = ("Dua-duanya dicatat.\n"
               "[CATAT tugas] - [ ] (tinggi) Fix bug\n"
               "[CATAT agenda] - 2026-09-08 09:00 Standup")
    bersih, perintah = catat.pisahkan(jawaban)
    assert bersih == "Dua-duanya dicatat."
    assert [j for j, _ in perintah] == ["tugas", "agenda"]


def test_pisahkan_tidak_peka_huruf_besar_kecil():
    """Model tidak selalu menyalin penanda persis seperti yang diajarkan.
    Kalau [Catat agenda] tidak dikenali, permintaan pengguna hilang tanpa
    tersimpan — dan yang tersisa cuma penanda mentah di layar."""
    for penanda in ("[CATAT agenda]", "[catat agenda]", "[Catat Agenda]"):
        _, perintah = catat.pisahkan(f"{penanda} - 2026-09-08 09:00 Rapat")
        assert perintah == [("agenda", "- 2026-09-08 09:00 Rapat")], penanda


def test_pisahkan_penanda_tanpa_isi_diabaikan():
    _, perintah = catat.pisahkan("[CATAT agenda]")
    assert perintah == []


# ---------- menulis ----------

def test_tulis_menambah_baris_ke_berkas_agenda(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "Agenda.md").write_text("# Agenda\n", encoding="utf-8")

    berkas = catat.tulis("agenda", "- 2026-09-08 14:30 Rapat",
                         proyek=tmp_path / "proyek", vault=vault)

    assert berkas == vault / "Agenda.md"
    assert berkas.read_text(encoding="utf-8") == \
        "# Agenda\n- 2026-09-08 14:30 Rapat\n"


def test_tulis_membuat_berkas_kalau_belum_ada(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    berkas = catat.tulis("agenda", "- 2026-09-08 14:30 Rapat",
                         proyek=tmp_path / "proyek", vault=vault)
    assert berkas.is_file()


def test_tulis_tidak_pernah_menimpa_isi_lama(tmp_path):
    """Menambah baris, tidak pernah menulis ulang berkas utuh — vault berisi
    catatan pribadi pengguna yang tidak ada hubungannya dengan LYRA."""
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "Agenda.md").write_text("catatan pribadi\n", encoding="utf-8")
    catat.tulis("agenda", "- 2026-09-08 14:30 Rapat",
                proyek=tmp_path / "proyek", vault=vault)
    assert "catatan pribadi" in (vault / "Agenda.md").read_text(encoding="utf-8")


def test_tulis_menambah_baris_baru_kalau_berkas_tidak_diakhiri_baris_baru(tmp_path):
    """Tanpa ini baris baru menempel di ujung baris terakhir dan dua-duanya
    jadi tidak terbaca."""
    vault = tmp_path / "vault"
    vault.mkdir()
    (vault / "Agenda.md").write_text("- 2026-09-07 08:00 Lama", encoding="utf-8")
    catat.tulis("agenda", "- 2026-09-08 14:30 Baru",
                proyek=tmp_path / "proyek", vault=vault)
    assert (vault / "Agenda.md").read_text(encoding="utf-8") == (
        "- 2026-09-07 08:00 Lama\n- 2026-09-08 14:30 Baru\n")


def test_tulis_tugas_masuk_ke_berkas_project(tmp_path):
    vault = tmp_path / "vault"
    (vault / "Tugas").mkdir(parents=True)
    proyek = tmp_path / "proyekku"

    berkas = catat.tulis("tugas", "- [ ] (tinggi) Fix bug login",
                         proyek=proyek, vault=vault)

    assert berkas == vault / "Tugas" / "proyekku.md"


# ---------- menolak ----------

def test_tulis_menolak_jenis_tak_dikenal(tmp_path):
    with pytest.raises(catat.PathDitolak):
        catat.tulis("catatan-pribadi", "- apa pun",
                    proyek=tmp_path, vault=tmp_path)


def test_tulis_menolak_baris_yang_tidak_berbentuk_butir(tmp_path):
    """Baris yang tidak lolos pola ditolak, tidak 'diperbaiki sebisanya' —
    penanda tidak boleh jadi jalan menyuntikkan isi sembarangan ke catatan
    pengguna."""
    vault = tmp_path / "vault"
    vault.mkdir()
    for jahat in ("rm -rf /", "biasa saja", "-", "-tanpa spasi"):
        with pytest.raises(catat.PathDitolak):
            catat.tulis("agenda", jahat, proyek=tmp_path, vault=vault)


def test_tulis_menolak_baris_dengan_baris_baru(tmp_path):
    """Satu penanda menulis satu baris. Baris baru yang diselipkan bisa
    menambahkan isi yang tidak pernah ditinjau."""
    vault = tmp_path / "vault"
    vault.mkdir()
    with pytest.raises(catat.PathDitolak):
        catat.tulis("agenda", "- 2026-09-08 14:30 Rapat\n- baris selundupan",
                    proyek=tmp_path, vault=vault)


def test_tulis_menolak_vault_kosong(tmp_path):
    with pytest.raises(catat.PathDitolak):
        catat.tulis("agenda", "- 2026-09-08 14:30 Rapat",
                    proyek=tmp_path, vault=None)


def test_tulis_selalu_mendarat_di_dalam_vault(tmp_path):
    """Nama project ikut menyusun path berkas tugas, dan project aktif bisa
    diganti pengguna. Apa pun bentuk nama itu, tulisannya tidak boleh
    mendarat di luar vault.

    Hari ini path_berkas_tugas() memakai .name sehingga komponen naik-folder
    sudah terbuang. Tes ini menjaga sifat itu tetap benar walau helper-nya
    berubah nanti — catat.tulis memeriksanya sendiri, tidak menitipkannya.
    """
    vault = tmp_path / "vault"
    vault.mkdir()
    korban = tmp_path / "diluar"
    korban.mkdir()

    berkas = catat.tulis("tugas", "- [ ] jahat",
                         proyek=Path("../../diluar/tembus"), vault=vault)

    assert vault in berkas.parents
    assert not any(korban.iterdir())
