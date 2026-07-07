"""
tts.py
-------
TTS (Text-to-Speech) Katmani

TERIM: "TTS (Text-to-Speech / Metinden Sese)" - yazili bir metni,
konusma sesine ceviren teknoloji. Sesli asistanlarin "konusma" kismi
budur (VAD ise "dinleme" kismidir).

Bu modul UC farkli motoru, kaliteye gore siralanmis oncelikle dener:

1. edge-tts: Microsoft Edge'in "Read Aloud" ozelliginin kullandigi,
   sinir agi (neural) tabanli sesler. Ucretsiz, internet gerektirir,
   cok daha akici/dogal cikar (robotik degil). ONERILEN/varsayilan.
2. gTTS (Google Text-to-Speech): internet gerektirir, dogru telaffuz
   ama biraz daha "duz/monoton" bir tonlama.
3. pyttsx3: tamamen offline, ama isletim sisteminde kurulu Turkce ses
   paketi yoksa yanlis aksanla okuyabilir. Son care (internet yoksa).

"auto" modunda sirayla denenir, ilk basarili olan kullanilir.
"""

import os
import tempfile


# Bilinen, kaliteli Turkce neural sesler (edge-tts)
EDGE_TTS_VOICES = {
    "tr": "tr-TR-EmelNeural",       # kadin ses
    "tr-male": "tr-TR-AhmetNeural",  # erkek ses
    "en": "en-US-AriaNeural",
}


class SimpleTTS:
    """
    Kullanim:
        tts = SimpleTTS()
        wav_path = tts.synthesize("Merhaba, size nasil yardimci olabilirim?")
    """

    def __init__(self, rate=170, engine="auto", lang="tr"):
        """
        engine: "auto" (edge-tts -> gTTS -> pyttsx3 sirayla dener),
                "edge", "gtts", ya da "pyttsx3"
        lang: dil kodu ("tr" veya "en")
        """
        self.engine_choice = engine
        self.lang = lang
        self.rate = rate
        self._pyttsx3_engine = None  # tembel (lazy) yuklenir

    def _get_pyttsx3(self):
        if self._pyttsx3_engine is None:
            import pyttsx3
            self._pyttsx3_engine = pyttsx3.init()
            self._pyttsx3_engine.setProperty("rate", self.rate)
        return self._pyttsx3_engine

    def synthesize(self, text: str, output_path: str = None) -> str:
        """
        Metni sese cevirip bir ses dosyasi olarak kaydeder (.mp3 ya da .wav).

        Dondurur:
            Olusturulan dosyanin yolu

        Not: basarili olan motorun adi `self.last_used_engine` icinde,
        denenip basarisiz olanlarin hatalari `self.last_errors` icinde
        saklanir (arayuzde gostermek icin kullanilabilir).
        """
        chain = {
            "auto": [("edge-tts", self._synthesize_edge),
                     ("gTTS", self._synthesize_gtts),
                     ("pyttsx3", self._synthesize_pyttsx3)],
            "edge": [("edge-tts", self._synthesize_edge)],
            "gtts": [("gTTS", self._synthesize_gtts)],
            "pyttsx3": [("pyttsx3", self._synthesize_pyttsx3)],
        }[self.engine_choice]

        self.last_errors = []
        for name, fn in chain:
            try:
                result = fn(text, output_path)
                self.last_used_engine = name
                return result
            except Exception as e:
                self.last_errors.append((name, str(e)))
                if self.engine_choice != "auto":
                    raise
                print(f"[TTS] {name} basarisiz ({e}), siradaki denenecek...")

        self.last_used_engine = None
        raise RuntimeError(f"Hicbir TTS motoru calismadi. Hatalar: {self.last_errors}")

    def _synthesize_edge(self, text: str, output_path: str = None) -> str:
        import asyncio
        import edge_tts

        if output_path is None:
            fd, output_path = tempfile.mkstemp(suffix=".mp3")
            os.close(fd)
        elif not output_path.endswith(".mp3"):
            output_path = os.path.splitext(output_path)[0] + ".mp3"

        voice = EDGE_TTS_VOICES.get(self.lang, EDGE_TTS_VOICES["tr"])

        async def _run():
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(output_path)

        asyncio.run(_run())
        return output_path

    def _synthesize_gtts(self, text: str, output_path: str = None) -> str:
        from gtts import gTTS

        if output_path is None:
            fd, output_path = tempfile.mkstemp(suffix=".mp3")
            os.close(fd)
        elif not output_path.endswith(".mp3"):
            output_path = os.path.splitext(output_path)[0] + ".mp3"

        tts = gTTS(text=text, lang=self.lang)
        tts.save(output_path)
        return output_path

    def _synthesize_pyttsx3(self, text: str, output_path: str = None) -> str:
        if output_path is None:
            fd, output_path = tempfile.mkstemp(suffix=".wav")
            os.close(fd)

        engine = self._get_pyttsx3()
        engine.save_to_file(text, output_path)
        engine.runAndWait()
        return output_path

