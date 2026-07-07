"""
app.py
-------
EchoGuard - Gurultuye Dayanikli Konusma Kesme Algilama Dashboard'u

Bu dashboard, bir ses dosyasini (ornegin bir cagri kaydini) alir ve:
  1. Gurultu temizleme (DeepFilterNet3) uygular
  2. Iki farkli VAD yontemini (basit enerji esigi vs Silero VAD) karsilastirir
  3. Debounce tabanli karar motorunu calistirip "AI ne zaman durur/devam eder"
     kararini zaman cizelgesi (timeline) olarak gosterir

Calistirmak icin:
    pip install -r requirements.txt
    streamlit run app.py
"""

import streamlit as st
import numpy as np
import soundfile as sf
import matplotlib.pyplot as plt
import io
import time
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from modules.noise_reduction import NoiseReducer
from modules.vad import EnergyVAD, SileroVAD
from modules.decision_engine import BargeInDecisionEngine, CallState


# ---------------------------------------------------------------------------
# Model yukleme (Streamlit cache ile - sayfa her yenilendiginde tekrar
# yuklenmesin diye)
# ---------------------------------------------------------------------------
@st.cache_resource
def get_noise_reducer():
    return NoiseReducer()


@st.cache_resource
def get_silero_vad():
    return SileroVAD()


# ---------------------------------------------------------------------------
# Yardimci fonksiyonlar
# ---------------------------------------------------------------------------
def compute_energy_curve(audio, sr, win_ms=20, hop_ms=10):
    win = int(sr * win_ms / 1000)
    hop = int(sr * hop_ms / 1000)
    energies, times = [], []
    for start in range(0, len(audio) - win, hop):
        seg = audio[start:start + win]
        energies.append(np.sqrt(np.mean(seg ** 2)))
        times.append(start / sr)
    db = 20 * np.log10(np.array(energies) + 1e-8)
    return np.array(times), db


def run_decision_engine_energy(audio, sr, threshold_db, debounce_ms):
    """Basit enerji esigiyle beslenen karar motoru (eski/naive yontem)."""
    engine = BargeInDecisionEngine(debounce_ms=debounce_ms, frame_ms=20)
    win = int(sr * 0.02)
    hop = int(sr * 0.01)
    for start in range(0, len(audio) - win, hop):
        seg = audio[start:start + win]
        rms = np.sqrt(np.mean(seg ** 2))
        db = 20 * np.log10(rms + 1e-8)
        is_speech = db > threshold_db
        engine.update(is_speech, start / sr)
    return engine


def run_decision_engine_silero(audio, sr, silero_segments, debounce_ms):
    """
    Silero VAD'in buldugu konusma segmentleriyle beslenen karar motoru.

    TERIM: Bu, gurultunun AI'yi durdurmasini ONLEYEN yaklasimdir - cunku
    Silero VAD, gurultuyu zaten "konusma degil" olarak isaretledigi icin,
    karar motoru o bolgede hic "KESME_SUPHESI" durumuna bile gecmez.
    Gurultu, sistem tarafindan tamamen "yutulmus" (goz ardi edilmis) olur.
    """
    engine = BargeInDecisionEngine(debounce_ms=debounce_ms, frame_ms=20)
    hop = int(sr * 0.01)
    win = int(sr * 0.02)

    for start in range(0, len(audio) - win, hop):
        t = start / sr
        is_speech = any(s <= t <= e for s, e in silero_segments)
        engine.update(is_speech, t)
    return engine


def audio_bytes(audio, sr):
    buf = io.BytesIO()
    sf.write(buf, audio, sr, format="WAV")
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------

def render_file_analysis_tab():
    with st.sidebar:
        st.header("⚙️ Ayarlar")
        uploaded = st.file_uploader("Ses dosyasi yukle (.wav)", type=["wav"])

        st.subheader("VAD Ayarlari")
        vad_input_source = st.radio(
            "Silero VAD hangi sesle calissin?",
            ["Orijinal (ham) ses", "Temizlenmis ses"],
            index=0,
            help=(
                "Onemli bulgu: DeepFilterNet gurultuyu temizlerken gercek/kisik "
                "insan sesini de bastirabiliyor. Silero VAD, ham ses uzerinde "
                "bile gercek konusmayi gurultuden ayirt edebiliyor - bu yuzden "
                "VAD karari icin ham ses genelde daha guvenilir olabilir."
            )
        )
        silero_threshold = st.slider(
            "Silero hassasiyeti (dusuk = daha hassas)", 0.05, 0.9, 0.5, step=0.05
        )
        vad_source = st.radio(
            "Karar motorunu besleyen VAD yontemi",
            ["Silero VAD (akilli, onerilen)", "Basit enerji esigi (naive)"],
            index=0,
            help="Silero VAD secilirse, gurultu AI'yi durdurmaz - tamamen goz ardi edilir."
        )
        threshold_db = st.slider("Enerji esigi (dB)", -60, -10, -35)
        debounce_ms = st.slider("Debounce suresi (ms)", 50, 1000, 300, step=50)

        st.subheader("Gurultu Temizleme")
        apply_denoise = st.checkbox("DeepFilterNet uygula", value=True)

        st.markdown("---")
        st.markdown(
            "**Terimler icin:** README.md dosyasindaki sozlugu inceleyebilirsin."
        )

    if uploaded is None:
        st.info("Baslamak icin sol menuden bir .wav dosyasi yukle.")
        return

    audio, sr = sf.read(uploaded)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    audio = audio.astype(np.float32)

    st.audio(audio_bytes(audio, sr), format="audio/wav")

    col1, col2 = st.columns(2)
    col1.metric("Sure", f"{len(audio)/sr:.2f} s")
    col2.metric("Ornekleme Hizi", f"{sr} Hz")

    # ---------------------------------------------------------------------------
    # 1) Gurultu temizleme
    # ---------------------------------------------------------------------------
    st.header("1️⃣ Gurultu Temizleme (DeepFilterNet3)")

    if apply_denoise:
        with st.spinner("Model yukleniyor ve ses temizleniyor..."):
            reducer = get_noise_reducer()
            clean_audio = reducer.process(audio, sr)
    else:
        clean_audio = audio

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Orijinal**")
        st.audio(audio_bytes(audio, sr), format="audio/wav")
    with c2:
        st.markdown("**Temizlenmis**" if apply_denoise else "**Temizleme kapali**")
        st.audio(audio_bytes(clean_audio, sr), format="audio/wav")

    t_orig, db_orig = compute_energy_curve(audio, sr)
    t_clean, db_clean = compute_energy_curve(clean_audio, sr)

    fig, ax = plt.subplots(figsize=(12, 3))
    ax.plot(t_orig, db_orig, label="Orijinal", alpha=0.7, color="crimson")
    ax.plot(t_clean, db_clean, label="Temizlenmis", alpha=0.9, color="seagreen")
    ax.axhline(threshold_db, color="black", linestyle="--", alpha=0.5, label="VAD esigi")
    ax.set_xlabel("Zaman (s)")
    ax.set_ylabel("Enerji (dB)")
    ax.legend()
    ax.set_title("Enerji Karsilastirmasi")
    st.pyplot(fig)

    # ---------------------------------------------------------------------------
    # 2) VAD karsilastirmasi
    # ---------------------------------------------------------------------------
    st.header("2️⃣ VAD Karsilastirmasi: Basit Esik vs Silero VAD")

    evad = EnergyVAD(threshold_db=threshold_db, min_duration_ms=debounce_ms)
    energy_segments = evad.detect(clean_audio, sr)

    with st.spinner("Silero VAD calisiyor..."):
        svad = get_silero_vad()
        silero_input_audio = audio if vad_input_source.startswith("Orijinal") else clean_audio
        silero_segments = svad.detect(silero_input_audio, sr, threshold=silero_threshold)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Basit Enerji Esigi VAD**")
        if energy_segments:
            for s, e in energy_segments:
                st.write(f"🔊 {s:.2f}s - {e:.2f}s")
        else:
            st.write("Konusma algilanmadi")

    with c2:
        st.markdown("**Silero VAD (akilli)**")
        if silero_segments:
            for s, e in silero_segments:
                st.write(f"🗣️ {s:.2f}s - {e:.2f}s")
        else:
            st.write("Konusma algilanmadi")

    # ---------------------------------------------------------------------------
    # 3) Karar motoru zaman cizelgesi
    # ---------------------------------------------------------------------------
    st.header("3️⃣ Karar Motoru - AI Ne Zaman Durur/Devam Eder?")

    if vad_source.startswith("Silero"):
        engine = run_decision_engine_silero(clean_audio, sr, silero_segments, debounce_ms)
        st.success(
            "🛡️ Silero VAD kullaniliyor: gurultu 'konusma' sayilmadigi icin AI "
            "durdurulmayacak, gurultu tamamen goz ardi edilecek (yutulacak)."
        )
    else:
        engine = run_decision_engine_energy(clean_audio, sr, threshold_db, debounce_ms)
        st.warning(
            "⚠️ Basit enerji esigi kullaniliyor: gurultu de 'konusma' sanilabilir, "
            "AI yanlislikla durdurulabilir."
        )

    state_to_y = {
        CallState.AI_SPEAKING.value: 2,
        CallState.SUSPECTED_INTERRUPT.value: 1,
        CallState.USER_SPEAKING.value: 0,
    }
    colors = {
        CallState.AI_SPEAKING.value: "seagreen",
        CallState.SUSPECTED_INTERRUPT.value: "orange",
        CallState.USER_SPEAKING.value: "crimson",
    }

    times = [h[0] for h in engine.history]
    states = [h[1] for h in engine.history]
    ys = [state_to_y[s] for s in states]

    fig2, ax2 = plt.subplots(figsize=(12, 2.5))
    for i in range(len(times) - 1):
        ax2.plot(
            [times[i], times[i + 1]], [ys[i], ys[i]],
            color=colors[states[i]], linewidth=4
        )
    ax2.set_yticks([0, 1, 2])
    ax2.set_yticklabels(["KULLANICI\nKONUSUYOR", "KESME\nSUPHESI", "AI\nKONUSUYOR"])
    ax2.set_xlabel("Zaman (s)")
    ax2.set_title("Durum Zaman Cizelgesi (State Timeline)")
    st.pyplot(fig2)

    n_interrupts = sum(1 for s in states if s == CallState.USER_SPEAKING.value)
    st.metric(
        "AI'nin gercekten durduruldugu kare sayisi",
        n_interrupts,
        help="Debounce filtresinden gecip 'gercek kesinti' sayilan kare adedi"
    )

    st.markdown("---")
    st.caption(
        "EchoGuard demo projesi — VAD, gurultu temizleme ve gercek zamanli "
        "karar mimarisi kavramlarini gostermek icin gelistirilmistir."
    )
