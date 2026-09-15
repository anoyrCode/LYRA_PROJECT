"""Uji antrean suara halaman LYRA di Chrome headless.

Alat pengembangan, bukan bagian dari LYRA yang berjalan. pytest tidak
menjangkau perilaku halaman (lihat periksa_halaman.py), padahal logika antrean
suara penuh balapan: potongan yang datang telat, hotkey yang ditekan sebelum
potongan pertama tiba, bacaan baru yang memotong bacaan lama, LYRA yang
dinyalakan ulang selagi tabnya tetap terbuka.

Telinga sungguhan dinyalakan di port cadangan, supaya halaman yang diuji
persis halaman yang dilayani LYRA — termasuk isian __PORT_WS__ — lalu pesan
bacaan disuntikkan lewat penangan WebSocket halaman itu sendiri.

Audio diganti tiruan yang "selesai" setelah beberapa ratus milidetik. Yang
diuji logika antrean dan pemotongan, bukan kemampuan Chrome memutar MP3 —
itu sudah dipakai LYRA sejak awal. Karena itu Chrome tidak perlu
--autoplay-policy. Urutan kejadian tiruannya meniru elemen media sungguhan,
karena di situlah jebakannya: saat audio habis, 'pause' datang LEBIH DULU
daripada 'ended'.

Jalankan dari akar proyek:

    .\\.venv\\Scripts\\python.exe -m tools.uji_antrean_suara
"""
from __future__ import annotations

import asyncio
import json
import sys
import threading
from pathlib import Path

from lyra.ear import Telinga
from tools.periksa_halaman import jalankan_periksa

# Jauh dari 8765/8766 milik LYRA, supaya uji ini bisa jalan selagi LYRA hidup.
PORT = 8795

SKRIP = r"""
(async () => {
  const hasil = {};
  hasil.fungsiAntreanAda =
    typeof terimaSuara === 'function' && typeof hentikanSuara === 'function';
  if (!hasil.fungsiAntreanAda) return JSON.stringify(hasil);

  const tidur = (ms) => new Promise((r) => setTimeout(r, ms));
  const pesan = (d) => ws.onmessage({ data: JSON.stringify(d) });
  const berbunyi = () => audioAktif !== null;

  // Audio tiruan: "selesai" setelah ms yang tertulis di alamatnya, "p:nama:ms".
  // Seperti elemen media sungguhan: saat habis, 'pause' datang lebih dulu
  // dengan `ended` sudah true, baru 'ended'; dan pause() mengirim 'pause'
  // secara tertunda, bukan seketika.
  const diputar = [];
  let tolakPutar = false;
  class AudioTiruan extends EventTarget {
    constructor(src) {
      super(); this.src = src; this._t = null; this.ended = false;
    }
    play() {
      if (tolakPutar) {
        return Promise.reject(new DOMException('ditolak', 'NotAllowedError'));
      }
      diputar.push(this.src);
      const ms = Number(this.src.split(':')[2]);
      this._t = setTimeout(() => {
        this.ended = true;
        this.dispatchEvent(new Event('pause'));
        this.dispatchEvent(new Event('ended'));
      }, ms);
      return Promise.resolve();
    }
    pause() {
      clearTimeout(this._t);
      setTimeout(() => this.dispatchEvent(new Event('pause')), 0);
    }
  }
  window.Audio = AudioTiruan;

  // 1. Potongan satu bacaan diputar berurutan, bukan saling memotong.
  pesan({ bacaan: 1 });
  pesan({ bacaan: 1, suara: 'p:1a:150' });
  pesan({ bacaan: 1, suara: 'p:1b:150' });
  pesan({ bacaan: 1, suara: 'p:1c:150' });
  await tidur(50);
  hasil.orbBeriakSelagiBerbunyi = window.J.bersuara === true;
  await tidur(700);
  hasil.berurutan = JSON.stringify(diputar) ===
    JSON.stringify(['p:1a:150', 'p:1b:150', 'p:1c:150']);
  hasil.orbPadamSetelahHabis = window.J.bersuara === false && !berbunyi();

  // 2. dengar() di tengah bacaan: berhenti, dan potongan susulan ditolak.
  diputar.length = 0;
  pesan({ bacaan: 2 });
  pesan({ bacaan: 2, suara: 'p:2a:2000' });
  await tidur(100);
  dengar(BAHASA);
  pesan({ bacaan: 2, suara: 'p:2b:100' });
  await tidur(300);
  hasil.dengarMemotong = !berbunyi() && !diputar.includes('p:2b:100');

  // 3. Nomor sudah diumumkan, dengar() sebelum potongan pertama tiba.
  diputar.length = 0;
  pesan({ bacaan: 3 });
  dengar(BAHASA);
  pesan({ bacaan: 3, suara: 'p:3a:100' });
  await tidur(300);
  hasil.potonganPertamaDitolak = diputar.length === 0;

  // 4. Kotak ketik, chip, dan ikon suara masing-masing memotong.
  keadaan('diam', 'siap');
  pesan({ bacaan: 4 });
  pesan({ bacaan: 4, suara: 'p:4a:2000' });
  await tidur(100);
  ketikEl.value = 'uji antrean suara';
  ketikEl.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }));
  hasil.ketikMemotong = !berbunyi();

  keadaan('diam', 'siap');
  pesan({ bacaan: 5 });
  pesan({ bacaan: 5, suara: 'p:5a:2000' });
  await tidur(100);
  chipSaran.querySelector('.chip').click();
  hasil.chipMemotong = !berbunyi();

  keadaan('diam', 'siap');
  pesan({ bacaan: 6 });
  pesan({ bacaan: 6, suara: 'p:6a:2000' });
  await tidur(100);
  tombolSuara.click();                          // matikan suara
  hasil.ikonMemotong = !berbunyi();
  pesan({ bacaan: 7 });
  pesan({ bacaan: 7, suara: 'p:7a:100' });
  await tidur(50);
  hasil.bisuTetapBisu = !berbunyi();
  tombolSuara.click();                          // nyalakan lagi

  // 5. Bacaan baru memotong yang lama; sisa bacaan lama yang telat ditolak.
  diputar.length = 0;
  pesan({ bacaan: 8 });
  pesan({ bacaan: 8, suara: 'p:8a:2000' });
  await tidur(100);
  pesan({ bacaan: 9 });
  pesan({ bacaan: 9, suara: 'p:9a:150' });
  pesan({ bacaan: 8, suara: 'p:8b:100' });      // telat
  await tidur(400);
  hasil.baruMemotongLama = JSON.stringify(diputar) ===
    JSON.stringify(['p:8a:2000', 'p:9a:150']);

  // 6. Chrome menolak memutar: pesan "klik halaman" muncul sekali per bacaan,
  //    dan antreannya benar-benar berhenti — bukan macet dengan orb beriak.
  const hitung = () =>
    document.body.textContent.split('Klik halaman ini sekali').length - 1;
  const sebelum = hitung();
  tolakPutar = true;
  pesan({ bacaan: 10 });
  pesan({ bacaan: 10, suara: 'p:10a:100' });
  pesan({ bacaan: 10, suara: 'p:10b:100' });
  pesan({ bacaan: 10, suara: 'p:10c:100' });
  await tidur(300);
  tolakPutar = false;
  hasil.pesanKlikSekaliPerBacaan = hitung() - sebelum === 1;
  hasil.tolakAutoplayMenghentikanAntrean = !berbunyi() &&
    window.J.bersuara === false && antreanSuara.length === 0;

  // 7. LYRA dinyalakan ulang dengan tab tetap terbuka: sambungan baru, dan
  //    nomor bacaannya mulai dari 1 lagi. Halaman tidak boleh jadi bisu.
  ws.onopen();
  diputar.length = 0;
  pesan({ bacaan: 1 });
  pesan({ bacaan: 1, suara: 'p:r1:100' });
  await tidur(250);
  hasil.dinyalakanUlangTetapBersuara = diputar.includes('p:r1:100');

  // 8. Potongan dari bacaan yang tidak pernah diumumkan ke halaman ini — tab
  //    tersambung ulang atau dimuat ulang di tengah bacaan — tidak diputar.
  //    Nomornya sengaja besar supaya tidak lolos hanya karena nomor lama.
  ws.onopen();
  diputar.length = 0;
  pesan({ bacaan: 102, suara: 'p:u102:100' });
  await tidur(250);
  hasil.potonganTanpaPengumumanDitolak = diputar.length === 0;

  // 9. Bacaan yang datang selagi suara dimatikan tidak dilanjutkan dari
  //    tengah begitu suara dinyalakan lagi.
  diputar.length = 0;
  tombolSuara.click();                          // matikan
  pesan({ bacaan: 103 });
  pesan({ bacaan: 103, suara: 'p:m103a:100' });
  pesan({ bacaan: 103, suara: 'p:m103b:100' });
  tombolSuara.click();                          // nyalakan lagi
  pesan({ bacaan: 103, suara: 'p:m103c:100' });
  await tidur(250);
  hasil.bisuLaluNyalaTidakMelanjutkan = diputar.length === 0;

  // 10. Bacaan yang diumumkan selagi mikrofon mendengarkan tidak diputar —
  //     suaranya akan ikut tertangkap pengenalan suara.
  diputar.length = 0;
  keadaan('dengar', 'mendengar');
  pesan({ bacaan: 104 });
  pesan({ bacaan: 104, suara: 'p:d104:100' });
  await tidur(250);
  keadaan('diam', 'siap');
  hasil.diumumkanSaatMendengarDitolak = diputar.length === 0;

  // 11. Giliran baru yang dimulai Python (pantulan {ucapan}) menghentikan
  //     sisa bacaan lama yang sudah terlanjur terkirim.
  diputar.length = 0;
  pesan({ bacaan: 105 });
  pesan({ bacaan: 105, suara: 'p:g105a:2000' });
  pesan({ bacaan: 105, suara: 'p:g105b:100' });
  await tidur(100);
  pesan({ ucapan: 'perintah berikutnya' });
  await tidur(300);
  hasil.giliranBaruMemotong = !berbunyi() && !diputar.includes('p:g105b:100');

  // 12. Jeda dari luar (tombol media keyboard) menghentikan bacaan, bukan
  //     membuat antrean macet dengan orb terus beriak.
  diputar.length = 0;
  pesan({ bacaan: 106 });
  pesan({ bacaan: 106, suara: 'p:j106a:2000' });
  pesan({ bacaan: 106, suara: 'p:j106b:100' });
  await tidur(100);
  if (audioAktif) audioAktif.pause();
  await tidur(300);
  hasil.jedaDariLuarMenghentikan = !berbunyi() &&
    window.J.bersuara === false && antreanSuara.length === 0 &&
    !diputar.includes('p:j106b:100');

  return JSON.stringify(hasil);
})()
"""


def _nyalakan_telinga() -> None:
    """Nyalakan Telinga di utas sendiri.

    jalankan_periksa() memakai asyncio.run() di utas utama dan menahan utas
    itu sampai selesai, jadi server halaman butuh event loop-nya sendiri.
    """
    siap = threading.Event()
    galat: list[BaseException] = []

    def jalan() -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        telinga = Telinga(PORT, "id-ID", proyek=Path.cwd())
        try:
            loop.run_until_complete(telinga.mulai())
        except BaseException as e:            # port terpakai, dan sejenisnya
            galat.append(e)
            siap.set()
            return
        siap.set()
        loop.run_forever()

    threading.Thread(target=jalan, daemon=True).start()
    if not siap.wait(10):
        raise RuntimeError("Telinga tidak menyala dalam 10 detik")
    if galat:
        raise galat[0]


def main() -> int:
    _nyalakan_telinga()
    mentah = jalankan_periksa(
        f"http://localhost:{PORT + 1}/", SKRIP,
        tunggu="typeof ws !== 'undefined' && ws.readyState === 1")
    if not mentah:
        print("  GAGAL  skrip uji tidak mengembalikan apa pun")
        return 1
    hasil = json.loads(mentah)
    for nama, lulus in hasil.items():
        print(f"  {'LULUS' if lulus is True else 'GAGAL'}  {nama}")
    return 0 if all(v is True for v in hasil.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
