"""
test_decision_engine.py
-------------------------
Karar motoru (decision_engine.py) icin birim testler (unit tests).

TERIM: "Unit test (birim testi)" - bir kod parcasinin (fonksiyon/sinif)
tek basina, izole bir sekilde dogru calisip calismadigini kontrol eden
otomatik test. Bu testler dis bagimlilik (model, ses dosyasi vb.)
gerektirmez, bu yuzden cok hizli calisir.

Calistirmak icin:
    pytest tests/test_decision_engine.py -v
"""

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from modules.decision_engine import BargeInDecisionEngine, CallState


def test_starts_in_ai_speaking_state():
    """Motor, baslangicta AI_SPEAKING durumunda olmali."""
    engine = BargeInDecisionEngine()
    assert engine.state == CallState.AI_SPEAKING


def test_short_noise_burst_does_not_interrupt():
    """
    KRITIK TEST: Bugunku analizimizin temel bulgusu - kisa (debounce
    suresinden daha kisa) bir ses patlamasi AI'yi durdurmamali.
    """
    engine = BargeInDecisionEngine(debounce_ms=300, frame_ms=20)
    # debounce_frames = 300/20 = 15 kare gerekiyor, biz sadece 3 kare (60ms) veriyoruz
    for i in range(3):
        engine.update(is_speech=True, timestamp=i * 0.02)
    # Hemen ardindan sessizlik
    engine.update(is_speech=False, timestamp=0.08)

    assert engine.state == CallState.AI_SPEAKING, (
        "Kisa gurultu patlamasi yanlislikla AI'yi durdurdu!"
    )


def test_sustained_speech_triggers_interrupt():
    """
    Debounce suresinden UZUN, kesintisiz bir konusma gercekten
    AI'yi durdurmali (KULLANICI_KONUSUYOR durumuna gecmeli).
    """
    engine = BargeInDecisionEngine(debounce_ms=300, frame_ms=20)
    # 20 kare = 400ms, debounce (300ms=15 kare) esigini asiyor
    for i in range(20):
        engine.update(is_speech=True, timestamp=i * 0.02)

    assert engine.state == CallState.USER_SPEAKING, (
        "Uzun sureli gercek konusma AI'yi durdurmadi!"
    )


def test_recovers_after_false_alarm():
    """
    Yanlis alarm sonrasi (kisa ses patlamasi bitince), motor tekrar
    AI_SPEAKING durumuna donmeli - 'takilip kalmamali'.
    """
    engine = BargeInDecisionEngine(debounce_ms=300, frame_ms=20)
    engine.update(is_speech=True, timestamp=0.0)   # supheli durum baslar
    engine.update(is_speech=False, timestamp=0.02)  # aslinda gurultuymus
    engine.update(is_speech=False, timestamp=0.04)

    assert engine.state == CallState.AI_SPEAKING


def test_cooldown_after_user_speaking():
    """
    Kullanici konusmayi bitirip yeterince (cooldown_ms) sessiz kalinca,
    sistem AI_SPEAKING durumuna geri donmeli.
    """
    engine = BargeInDecisionEngine(debounce_ms=100, frame_ms=20, cooldown_ms=100)

    # Once gercek bir kesinti olustur (>=100ms surekli konusma)
    for i in range(10):
        engine.update(is_speech=True, timestamp=i * 0.02)
    assert engine.state == CallState.USER_SPEAKING

    # Simdi yeterince uzun sessizlik ver (>=100ms = 5 kare)
    for i in range(10, 20):
        engine.update(is_speech=False, timestamp=i * 0.02)

    assert engine.state == CallState.AI_SPEAKING, (
        "Kullanici sustuktan sonra AI tekrar konusmaya donmedi!"
    )


def test_reset_clears_state():
    """reset() cagrisi, motoru baslangic durumuna dondurmeli."""
    engine = BargeInDecisionEngine(debounce_ms=100, frame_ms=20)
    for i in range(10):
        engine.update(is_speech=True, timestamp=i * 0.02)
    assert engine.state == CallState.USER_SPEAKING

    engine.reset()
    assert engine.state == CallState.AI_SPEAKING
    assert engine.history == []


def test_history_records_every_frame():
    """history listesi, islenen her kare icin bir kayit icermeli."""
    engine = BargeInDecisionEngine()
    n_frames = 15
    for i in range(n_frames):
        engine.update(is_speech=False, timestamp=i * 0.02)

    assert len(engine.history) == n_frames
