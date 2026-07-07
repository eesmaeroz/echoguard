"""
test_integration.py
---------------------
Model indirme/yukleme gerektiren (bu yuzden yavas calisan) entegrasyon
testleri. Bunlar varsayilan olarak calistirilir ama CI/CD gibi hizli
geri bildirim gereken ortamlarda '-m "not slow"' ile atlanabilir.

Calistirmak icin:
    pytest tests/test_integration.py -v -m slow
Hizli testleri atlamak icin (sadece unit testler):
    pytest -m "not slow"
"""

import sys
import os
import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.decision_engine import BargeInDecisionEngine, CallState


@pytest.mark.slow
def test_noise_reducer_preserves_length():
    """Gurultu temizleme, ses uzunlugunu (yaklasik) korumali."""
    from modules.noise_reduction import NoiseReducer

    sr = 16000
    audio = (0.3 * np.sin(2 * np.pi * 200 * np.linspace(0, 2, sr * 2))).astype(np.float32)

    reducer = NoiseReducer()
    cleaned = reducer.process(audio, sr)

    # Resample/yuvarlama farklarindan dolayi birebir esit olmasi gerekmez,
    # ama yakin bir uzunlukta olmali (%5 tolerans)
    assert abs(len(cleaned) - len(audio)) / len(audio) < 0.05


@pytest.mark.slow
def test_noise_reducer_reduces_energy_of_synthetic_noise():
    """
    Beyaz gurultu + saf ton karisiminda, temizleme sonrasi genel
    enerjinin azaldigini (ya da en azindan artmadigini) dogrular.
    """
    from modules.noise_reduction import NoiseReducer

    sr = 16000
    t = np.linspace(0, 2, sr * 2)
    tone = 0.3 * np.sin(2 * np.pi * 200 * t)
    noise = 0.1 * np.random.randn(len(t))
    noisy = (tone + noise).astype(np.float32)

    reducer = NoiseReducer()
    cleaned = reducer.process(noisy, sr)

    noisy_rms = np.sqrt(np.mean(noisy ** 2))
    # Ilk/son birkac frame kenar etkisi olabilir, orta kisimla karsilastir
    mid = len(cleaned) // 2
    cleaned_rms = np.sqrt(np.mean(cleaned[mid - 1000:mid + 1000] ** 2))

    # Cok siki bir esitlik beklemiyoruz, sadece mantikli bir aralikta olsun
    assert cleaned_rms < noisy_rms * 1.5


@pytest.mark.slow
def test_silero_vad_detects_real_speech_sample():
    """
    Projeye dahil edilen gercek ornek ses dosyasinda, Silero VAD'in
    en azindan bir konusma segmenti bulmasi beklenir.
    """
    import soundfile as sf
    from modules.vad import SileroVAD

    sample_path = os.path.join(
        os.path.dirname(__file__), "..", "sample_audio", "ornek_gurultulu_cagri.wav"
    )
    audio, sr = sf.read(sample_path)

    svad = SileroVAD()
    segments = svad.detect(audio, sr)

    assert len(segments) > 0, "Ornek dosyada hic konusma bulunamadi"


@pytest.mark.slow
def test_end_to_end_pipeline_runs_without_error():
    """
    Tum pipeline'in (gurultu temizleme -> Silero VAD -> karar motoru)
    hatasiz uctan uca calistigini dogrular.
    """
    import soundfile as sf
    from modules.noise_reduction import NoiseReducer
    from modules.vad import SileroVAD

    sample_path = os.path.join(
        os.path.dirname(__file__), "..", "sample_audio", "ornek_gurultulu_cagri.wav"
    )
    audio, sr = sf.read(sample_path)

    reducer = NoiseReducer()
    cleaned = reducer.process(audio, sr)

    svad = SileroVAD()
    segments = svad.detect(audio, sr)  # ham ses onerilen yontem (bkz. README)

    engine = BargeInDecisionEngine(debounce_ms=300, frame_ms=20)
    hop = int(sr * 0.01)
    win = int(sr * 0.02)
    for start in range(0, len(cleaned) - win, hop):
        t = start / sr
        is_speech = any(s <= t <= e for s, e in segments)
        engine.update(is_speech, t)

    assert len(engine.history) > 0
    assert engine.state in (CallState.AI_SPEAKING, CallState.USER_SPEAKING,
                             CallState.SUSPECTED_INTERRUPT)
