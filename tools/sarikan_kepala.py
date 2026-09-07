"""Sarikan geometri kepala dari berkas .glb jadi aset kecil untuk halaman.

KENAPA TIDAK MEMAKAI GLTFLoader: yang dibutuhkan halaman cuma titik dan
garis, bukan material, tekstur, animasi, maupun skin. Memuat GLTFLoader
berarti menambah ~150 KB JavaScript dan sebuah import map, untuk kemudian
membuang hampir semua yang dibacanya. Penyarian ini dilakukan SEKALI di sini,
dan halaman cukup mengambil berkas kecil lalu menyusun BufferGeometry
langsung.

Sumber model: LeePerrySmith.glb dari repositori three.js, hasil pemindaian
3D oleh Lee Perry-Smith, lisensi Creative Commons Attribution 3.0. Lisensinya
mensyaratkan penyebutan sumber — lihat lyra/vendor/kepala.LISENSI.txt.

Jalankan ulang hanya kalau modelnya diganti:
    python tools/sarikan_kepala.py <sumber.glb> lyra/vendor/kepala.bin
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

# Berapa segitiga yang disimpan. Model aslinya puluhan ribu — jauh lebih
# rinci daripada yang bisa dilihat di kotak 150px, dan setiap segitiga yang
# tidak terlihat tetap dibayar dengan berkas yang lebih besar dan simpul yang
# lebih banyak digambar tiap frame.
SEGITIGA_DIPAKAI = 2200

# Posisi disimpan sebagai int16 (-32768..32767), bukan float32. Kepala ini
# digambar setinggi ~150 piksel; ketelitian 1/32768 jauh melampaui yang bisa
# dibedakan mata, dan ini memangkas berkasnya jadi setengah.
SKALA = 32000


def baca_glb(path: Path):
    data = path.read_bytes()
    ajaib, versi, panjang = struct.unpack_from("<4sII", data, 0)
    if ajaib != b"glTF":
        raise ValueError("bukan berkas .glb")

    isi_json = biner = None
    o = 12                       # lewati header berkas
    while o + 8 <= panjang:
        # Header tiap potongan 8 byte: panjang lalu jenis. Panjangnya sudah
        # dibulatkan ke kelipatan 4 oleh spesifikasi glTF, jadi tidak perlu
        # ada penyelarasan tambahan di sini.
        n, jenis = struct.unpack_from("<II", data, o)
        potongan = data[o + 8:o + 8 + n]
        if jenis == 0x4E4F534A:                        # 'JSON'
            isi_json = json.loads(potongan.decode("utf-8"))
        elif jenis == 0x004E4942:                      # 'BIN\0'
            biner = potongan
        o += 8 + n
    if isi_json is None or biner is None:
        raise ValueError("potongan JSON atau BIN tidak ada")
    return isi_json, biner


_UKURAN = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
_FORMAT = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
_JUMLAH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def baca_accessor(g, biner, indeks):
    a = g["accessors"][indeks]
    bv = g["bufferViews"][a["bufferView"]]
    komponen = _JUMLAH[a["type"]]
    lebar = _UKURAN[a["componentType"]] * komponen
    langkah = bv.get("byteStride") or lebar
    awal = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    fmt = "<" + _FORMAT[a["componentType"]] * komponen

    hasil = []
    for i in range(a["count"]):
        hasil.append(struct.unpack_from(fmt, biner, awal + i * langkah))
    return hasil


def sarikan(sumber: Path, tujuan: Path) -> None:
    g, biner = baca_glb(sumber)

    posisi, segitiga = [], []
    for mesh in g.get("meshes", []):
        for prim in mesh.get("primitives", []):
            if "POSITION" not in prim.get("attributes", {}):
                continue
            geser = len(posisi)
            posisi += baca_accessor(g, biner, prim["attributes"]["POSITION"])
            idx = [i[0] for i in baca_accessor(g, biner, prim["indices"])]
            segitiga += [tuple(v + geser for v in idx[i:i + 3])
                         for i in range(0, len(idx) - 2, 3)]

    print(f"model asli: {len(posisi)} simpul, {len(segitiga)} segitiga")

    # SEMUA simpul disimpan — itu awan titik yang jadi ciri utama tampilan
    # ini. Yang disarikan hanya segitiganya, dan segitiga itu merujuk simpul
    # yang sama, jadi tidak ada simpul yang digandakan.
    #
    # Kalau segitiganya disarikan lebih dulu lalu simpulnya diambil dari sana,
    # hasilnya segitiga terpencar yang tidak saling bersambung — garisnya
    # tidak membentuk jaring, cuma serpihan melayang.
    xs = [p[0] for p in posisi]
    ys = [p[1] for p in posisi]
    zs = [p[2] for p in posisi]
    pusat = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2,
             (min(zs) + max(zs)) / 2)
    jangkauan = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)) / 2

    keluar_simpul = [
        tuple(int(round((p[s] - pusat[s]) / jangkauan * SKALA))
              for s in range(3))
        for p in posisi
    ]

    # Diambil merata, bukan sepotong dari depan — memotong beruntun akan
    # menyisakan separuh wajah saja.
    langkah = max(1, len(segitiga) // SEGITIGA_DIPAKAI)
    keluar_segitiga = segitiga[::langkah][:SEGITIGA_DIPAKAI]

    print(f"disarikan : {len(keluar_simpul)} simpul (semua), "
          f"{len(keluar_segitiga)} segitiga")

    # Format: "KPL1", jumlah simpul, jumlah segitiga, lalu int16 xyz per
    # simpul dan uint16 abc per segitiga. Sengaja sesederhana mungkin —
    # halaman membacanya dengan dua baris DataView.
    with tujuan.open("wb") as f:
        f.write(b"KPL1")
        f.write(struct.pack("<II", len(keluar_simpul), len(keluar_segitiga)))
        for s in keluar_simpul:
            f.write(struct.pack("<hhh", *s))
        for t in keluar_segitiga:
            f.write(struct.pack("<HHH", *t))
    print(f"ditulis   : {tujuan} ({tujuan.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    sarikan(Path(sys.argv[1]), Path(sys.argv[2]))
