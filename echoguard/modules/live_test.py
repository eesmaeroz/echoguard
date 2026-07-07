"""
live_test.py
-------------
Canli Mikrofon Testi - Gercek Zamanli Barge-in Demosu

TERIM: "streamlit-webrtc" - tarayici uzerinden mikrofon/kamera erisimi
saglayan, WebRTC standardini kullanan bir Streamlit eklentisi. Ses
verisini kucuk kareler (frame) halinde, gercek zamanli olarak Python
tarafina aktarir.

TERIM: "Callback (geri cagirma) fonksiyonu" - ses karesi her geldiginde
otomatik olarak calisan fonksiyon. Bu fonksiyon COK HIZLI calismali,
yoksa ses akisinda kesinti/gecikme olusur - bu yuzden agir islemler
(gurultu temizleme gibi) callback icinde degil, ayri bir dongude yapilir.

Mimari:
    Mikrofon -> [callback: hafif, hizli] -> Kuyruk (queue)
             -> [ana dongu: VAD + karar motoru, biraz daha yavaş olabilir] -> Ekran

Bu, gercek production sistemlerinde de kullanilan bir desendir: ses
yakalama (capture) katmani ile isleme (processing) katmani ayri
calisir, boylece agir islemler ses akisini bozmaz.
"""

import streamlit as st
import numpy as np
import time
import queue
import av

from streamlit_webrtc import webrtc_streamer, WebRtcMode

from modules.decision_engine import BargeInDecisionEngine, CallState


def render_live_test_tab():
    st.subheader("🎙️ Canli Mikrofon Testi")
    st.markdown(
        "Mikrofonunu kullanarak **gercek zamanli** test yap: normal konus "
        "(gercek konusma algilanip 'kullanici konusuyor' durumuna gecmeli), "
        "sonra masaya vur/oksur/gurultu yap (bunlar goz ardi edilmeli, "
        "'AI konusuyor' durumunda kalmali)."
    )

    col1, col2, col3 = st.columns(3)
    with col1:
        threshold = st.slider("Silero hassasiyeti", 0.05, 0.9, 0.5, step=0.05, key="live_th")
    with col2:
        debounce_ms = st.slider("Debounce (ms)", 50, 1000, 300, step=50, key="live_db")
    with col3:
        apply_denoise = st.checkbox("Gurultu temizleme uygula (deneysel, gecikme ekler)", value=False, key="live_dn")

    st.markdown("---")
    st.markdown("### 🗣️ AI Konusma Simulasyonu (TTS)")
    st.caption(
        "Gercekci bir barge-in testi icin: asagidaki metni AI'nin 'soylemesini' "
        "saglayip, o calarken mikrofona konusarak/gurultu yaparak durumun nasil "
        "degistigini gozlemleyebilirsin."
    )
    ai_text = st.text_area(
        "AI'nin soyleyecegi metin",
        value="Merhaba, elbette anliyorum, sizi daha sonra tekrar arayacagim. Iyi gunler dilerim.",
        key="ai_tts_text",
    )

    lang_map = {"Turkce": "tr", "Ingilizce": "en"}
    selected_lang_label = st.selectbox(
        "Metnin dili", list(lang_map.keys()), key="tts_lang_select"
    )
    selected_lang = lang_map[selected_lang_label]

    if st.button("🔊 AI'yi konustur", key="tts_button"):
        with st.spinner("Ses uretiliyor... (edge-tts -> gTTS -> pyttsx3 sirayla denenir)"):
            from modules.tts import SimpleTTS
            cache_key = f"tts_engine_{selected_lang}"
            if cache_key not in st.session_state:
                st.session_state[cache_key] = SimpleTTS(engine="auto", lang=selected_lang)
            tts_obj = st.session_state[cache_key]
            wav_path = tts_obj.synthesize(ai_text)
            with open(wav_path, "rb") as f:
                st.session_state.tts_audio_bytes = f.read()
            st.session_state.tts_audio_format = (
                "audio/mp3" if wav_path.endswith(".mp3") else "audio/wav"
            )
            st.session_state.tts_used_engine = tts_obj.last_used_engine
            st.session_state.tts_errors = tts_obj.last_errors

    if "tts_used_engine" in st.session_state:
        if st.session_state.tts_used_engine == "edge-tts":
            st.success(f"✅ Kullanilan motor: **edge-tts** (en dogal ses)")
        elif st.session_state.tts_used_engine == "gTTS":
            st.info(f"ℹ️ Kullanilan motor: **gTTS** (edge-tts basarisiz oldu, bkz. asagisi)")
        else:
            st.warning(f"⚠️ Kullanilan motor: **pyttsx3** (offline, robotik/yabanci aksanli olabilir)")

        if st.session_state.get("tts_errors"):
            with st.expander("Denenen ama basarisiz olan motorlar (detay)"):
                for name, err in st.session_state.tts_errors:
                    st.code(f"{name}: {err}")

    if "tts_audio_bytes" in st.session_state:
        st.audio(
            st.session_state.tts_audio_bytes,
            format=st.session_state.get("tts_audio_format", "audio/wav"),

        )
        st.info(
            "💡 Bu ses calarken, asagidaki mikrofon testini de baslatip "
            "konusarak/gurultu yaparak sistemin nasil tepki verdigini izle. "
            "(Not: bu demo su an sesi otomatik durdurmuyor, sadece durumu "
            "gosteriyor - gercek bir sistemde bu durum bilgisiyle ses "
            "oynatici da JS/kontrol katmani uzerinden durdurulur.)"
        )

    st.markdown("---")
    st.warning(
        "⚠️ Not: Bu ozellik tarayicinin mikrofon iznini gerektirir. "
        "'Start' butonuna basinca tarayici izin isteyecektir."
    )

    if "audio_queue" not in st.session_state:
        st.session_state.audio_queue = queue.Queue()

    def audio_frame_callback(frame: av.AudioFrame):
        """
        HAFIF callback - sadece ses verisini alip kuyruga koyar.
        Agir isleme (VAD, gurultu temizleme) burada YAPILMAZ.
        """
        audio_np = frame.to_ndarray().astype(np.float32) / 32768.0
        if audio_np.ndim > 1:
            audio_np = audio_np.mean(axis=0)
        st.session_state.audio_queue.put((audio_np, frame.sample_rate))
        return frame

    webrtc_ctx = webrtc_streamer(
        key="echoguard-live",
        mode=WebRtcMode.SENDONLY,
        audio_frame_callback=audio_frame_callback,
        media_stream_constraints={"audio": True, "video": False},
        async_processing=True,
    )

    status_placeholder = st.empty()
    history_placeholder = st.empty()

    if webrtc_ctx.state.playing:
        from silero_vad import load_silero_vad, VADIterator

        if "vad_model" not in st.session_state:
            st.session_state.vad_model = load_silero_vad()

        vad_iterator = VADIterator(
            st.session_state.vad_model,
            threshold=threshold,
            sampling_rate=16000,
        )
        engine = BargeInDecisionEngine(debounce_ms=debounce_ms, frame_ms=20)

        reducer = None
        if apply_denoise:
            from modules.noise_reduction import NoiseReducer
            if "noise_reducer" not in st.session_state:
                st.session_state.noise_reducer = NoiseReducer()
            reducer = st.session_state.noise_reducer

        buffer = np.array([], dtype=np.float32)
        state_log = []
        start_time = time.time()

        # TERIM: Silero'nun beklegi kare boyutu 16kHz'de 512 ornek (32ms)
        CHUNK_SAMPLES = 512

        while webrtc_ctx.state.playing:
            try:
                audio_np, sr = st.session_state.audio_queue.get(timeout=1.0)
            except queue.Empty:
                continue

            # 16kHz'e resample (gerekirse)
            if sr != 16000:
                import librosa
                audio_np = librosa.resample(audio_np, orig_sr=sr, target_sr=16000)

            buffer = np.concatenate([buffer, audio_np])

            while len(buffer) >= CHUNK_SAMPLES:
                chunk = buffer[:CHUNK_SAMPLES]
                buffer = buffer[CHUNK_SAMPLES:]

                if reducer is not None:
                    chunk_to_check = reducer.process(chunk, 16000)
                else:
                    chunk_to_check = chunk

                import torch
                speech_dict = vad_iterator(torch.from_numpy(chunk_to_check), return_seconds=True)
                is_speech = speech_dict is not None and "start" in speech_dict

                t = time.time() - start_time
                state = engine.update(is_speech, t)
                state_log.append((t, state.value))

            # Ekrani guncelle
            current_state = engine.state.value
            color = {
                "AI_KONUSUYOR": "🟢",
                "KESME_SUPHESI": "🟡",
                "KULLANICI_KONUSUYOR": "🔴",
            }.get(current_state, "⚪")

            status_placeholder.markdown(f"## {color} Durum: **{current_state}**")

            recent = state_log[-100:]
            if recent:
                history_placeholder.line_chart(
                    {"durum": [
                        {"AI_KONUSUYOR": 2, "KESME_SUPHESI": 1, "KULLANICI_KONUSUYOR": 0}[s]
                        for _, s in recent
                    ]}
                )
    else:
        status_placeholder.info("Baslamak icin yukaridaki 'START' butonuna bas.")
