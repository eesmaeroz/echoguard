"""
tts.py
-------
TTS (Text-to-Speech) Katmani

TERIM: "TTS (Text-to-Speech / Metinden Sese)" - yazili bir metni,
konusma sesine ceviren teknoloji. Sesli asistanlarin "konusma" kismi
budur (VAD ise "dinleme" kismidir).

Bu modul iki farkli motoru destekler:

1. gTTS (Google Text-to-Speech): internet gerektirir, ama cok daha
   dogal ve dogru telaffuzlu Turkce ses uretir. Onerilen secenek.
2. pyttsx3: tamamen offline calisir, ama isletim sisteminde kurulu
   Turkce ses paketi yoksa (Windows'ta sikca karsilasilan bir durum),
   metni yanlis/yabanci bir aksanla okuyabilir.

Varsayilan davranis: once gTTS denenir (internet varsa dogal Turkce
ses), basarisiz olursa (internet yoksa vb.) otomatik olarak pyttsx3'e
gecilir.
"""

import os
import tempfile


class SimpleTTS:
    """
    Kullanim:
        tts = SimpleTTS()
        wav_path = tts.synthesize("Merhaba, size nasil yardimci olabilirim?")
    """

    def __init__(self, rate=170, engine="auto", lang="tr"):
        """
        engine: "auto" (once gTTS dene, olmazsa pyttsx3), "gtts", ya da "pyttsx3"
        lang: gTTS icin dil kodu (Turkce = "tr")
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
        """
        if self.engine_choice in ("auto", "gtts"):
            try:
                return self._synthesize_gtts(text, output_path)
            except Exception as e:
                if self.engine_choice == "gtts":
                    raise  # kullanici acikca gTTS istedi, hatayi gizleme
                # "auto" modunda sessizce pyttsx3'e dus
                print(f"[TTS] gTTS basarisiz ({e}), pyttsx3'e geciliyor...")

        return self._synthesize_pyttsx3(text, output_path)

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

