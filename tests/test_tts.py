import base64

import pytest

from jarvis.tts import jadikan_audio, jadikan_data_uri

SUARA = "id-ID-ArdiNeural"


@pytest.mark.jaringan
async def test_menghasilkan_audio_tidak_kosong():
    data = await jadikan_audio("Halo, ini uji suara.", SUARA)
    assert isinstance(data, bytes)
    assert len(data) > 1000


async def test_teks_kosong_menghasilkan_kosong():
    assert await jadikan_audio("   ", SUARA) == b""


async def test_teks_none_aman():
    assert await jadikan_audio("", SUARA) == b""


@pytest.mark.jaringan
async def test_data_uri_bisa_dimainkan_browser():
    uri = await jadikan_data_uri("Halo.", SUARA)
    assert uri.startswith("data:audio/mpeg;base64,")
    isi = base64.b64decode(uri.split(",", 1)[1])
    # MP3 diawali penanda ID3 atau frame sync 0xFF.
    assert isi[:3] == b"ID3" or isi[0] == 0xFF


async def test_data_uri_kosong_kalau_tidak_ada_teks():
    assert await jadikan_data_uri("  ", SUARA) == ""
