"""
test_vad.py
------------
EnergyVAD icin birim testler. SileroVAD/NoiseReducer testleri (model
indirme gerektirdigi ve yavas oldugu icin) ayri bir 'integration' test
dosyasindadir (test_integration.py) ve varsayilan olarak atlanabilir.
"""

import sys
import os
import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.vad import EnergyVAD


def make_tone(duration_s, sr=16000, amplitude=0.5, freq=200):
    """Test icin basit bir sinus tonu (sahte 'konusma') uretir."""
    t = np.linspace(0, duration_s, int(sr * duration_s), endpoint=False)
    return (amplitude * np.sin(2 * np.pi * freq * t)).astype(np.float32)


def make_silence(duration_s, sr=16000):
    return np.zeros(int(sr * duration_s), dtype=np.float32)


def test_detects_loud_segment():
    """Yeterince yuksek ve uzun bir ses, 'konusma' olarak algilanmali."""
    sr = 16000
    audio = np.concatenate([
        make_silence(0.5, sr),
        make_tone(1.0, sr, amplitude=0.5),
        make_silence(0.5, sr),
    ])
    vad = EnergyVAD(threshold_db=-30, min_duration_ms=300)
    segments = vad.detect(audio, sr)

    assert len(segments) == 1
    start, end = segments[0]
    assert 0.4 < start < 0.6
    assert 1.3 < end < 1.6


def test_ignores_short_burst_below_min_duration():
    """min_duration_ms'den kisa bir ses patlamasi goz ardi edilmeli."""
    sr = 16000
    audio = np.concatenate([
        make_silence(0.5, sr),
        make_tone(0.05, sr, amplitude=0.5),  # sadece 50ms - cok kisa
        make_silence(0.5, sr),
    ])
    vad = EnergyVAD(threshold_db=-30, min_duration_ms=300)
    segments = vad.detect(audio, sr)

    assert segments == [], "Kisa ses patlamasi yanlislikla konusma sayildi"


def test_pure_silence_detects_nothing():
    sr = 16000
    audio = make_silence(2.0, sr)
    vad = EnergyVAD(threshold_db=-30, min_duration_ms=300)
    segments = vad.detect(audio, sr)
    assert segments == []


def test_quiet_tone_below_threshold_ignored():
    """Esigin altinda kalan (cok kisik) bir ses, konusma sayilmamali."""
    sr = 16000
    audio = np.concatenate([
        make_silence(0.3, sr),
        make_tone(1.0, sr, amplitude=0.001),  # cok kisik
        make_silence(0.3, sr),
    ])
    vad = EnergyVAD(threshold_db=-30, min_duration_ms=300)
    segments = vad.detect(audio, sr)
    assert segments == []
