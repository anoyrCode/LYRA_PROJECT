import pytest

from jarvis.tts import jadikan_audio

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
