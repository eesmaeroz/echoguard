"""
decision_engine.py
--------------------
Karar Motoru (Decision Engine) - Barge-in State Machine

TERIM: "Barge-in" - kullanicinin, AI/sistem konusurken araya girip
konusmaya baslamasi. Sesli asistanlarin/cagri merkezi botlarinin bunu
dogru algilayip AI'nin konusmasini durdurmasi (ya da gurultude YANLIS
durdurmamasi) gereken kritik senaryo budur.

TERIM: "State machine (durum makinesi)" - sistemin her an belirli bir
"durumda" (state) oldugu ve olaylara gore baska bir duruma gectigi
tasarim modeli. Burada 3 durum var:
    AI_KONUSUYOR    -> AI ses uretiyor / oynatiyor
    KESME_SUPHESI   -> ses algilandi ama henuz emin degiliz (debounce bekleniyor)
    KULLANICI_KONUSUYOR -> gercekten kullanici konusuyor, AI durduruldu

TERIM: "Debounce" - kisa/ani bir sinyal degisimini (ornegin tek bir
gurultu patlamasi) "gercek olay" saymadan once, belirli bir sure
(ornegin 300ms) boyunca sinyalin surekli olmasini bekleme teknigi.
Elektronik dugmelerdeki "titreme" (bounce) sorununu cozmek icin
kullanilan yontemden esinlenmistir, ses/VAD sistemlerine de uygulanir.
"""

from enum import Enum
import time


class CallState(Enum):
    AI_SPEAKING = "AI_KONUSUYOR"
    SUSPECTED_INTERRUPT = "KESME_SUPHESI"
    USER_SPEAKING = "KULLANICI_KONUSUYOR"


class BargeInDecisionEngine:
    """
    Gercek zamanli, kare-kare (frame-by-frame) calisan karar motoru.

    Her yeni ses karesi (chunk) geldiginde `update()` cagrilir.
    VAD'in "konusma var" dedigi her karede sayac artar; sayac
    debounce_frames'e ulasinca durum degisir (AI durdurulur).

    Bu, sadece "VAD tetiklendi mi" sorusuna degil, "ne kadar SURE
    ve ne kadar guvenle" sorusuna da bakan, bugunku analizimizde
    eksikligi tespit edilen katmandir.
    """

    def __init__(self, debounce_ms: float = 300.0, frame_ms: float = 20.0,
                 cooldown_ms: float = 200.0):
        self.debounce_frames = max(1, int(debounce_ms / frame_ms))
        self.cooldown_frames = max(1, int(cooldown_ms / frame_ms))
        self.state = CallState.AI_SPEAKING
        self._speech_streak = 0
        self._silence_streak = 0
        self.history = []  # (zaman, durum) kayitlari - dashboard icin

    def update(self, is_speech: bool, timestamp: float):
        """
        Tek bir 20ms'lik kare icin karar gunceller.

        Parametreler:
            is_speech: bu karede VAD "konusma var" mi dedi (True/False)
            timestamp: bu karenin zaman damgasi (saniye), gorsellestirme icin

        Dondurur:
            Guncel CallState
        """
        if is_speech:
            self._speech_streak += 1
            self._silence_streak = 0
        else:
            self._silence_streak += 1
            self._speech_streak = 0

        if self.state == CallState.AI_SPEAKING:
            if self._speech_streak >= 1:
                self.state = CallState.SUSPECTED_INTERRUPT

        elif self.state == CallState.SUSPECTED_INTERRUPT:
            if self._speech_streak >= self.debounce_frames:
                # Yeterince uzun sureli, gercek bir kesinti -> AI'yi durdur
                self.state = CallState.USER_SPEAKING
            elif self._silence_streak >= 1:
                # Yanlis alarmdi (tek bir gurultu patlamasiydi) -> AI'ye devam ettir
                self.state = CallState.AI_SPEAKING

        elif self.state == CallState.USER_SPEAKING:
            if self._silence_streak >= self.cooldown_frames:
                # Kullanici bir sure sessiz kaldi -> AI tekrar konusabilir
                self.state = CallState.AI_SPEAKING

        self.history.append((timestamp, self.state.value))
        return self.state

    def reset(self):
        self.state = CallState.AI_SPEAKING
        self._speech_streak = 0
        self._silence_streak = 0
        self.history = []
