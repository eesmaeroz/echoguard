"""
vad.py
-------
VAD (Voice Activity Detection) Katmani

TERIM: "VAD" - bir ses sinyalinde "insan konusmasi var mi yok mu" karari
veren sistem/algoritma. Cagri merkezi, sesli asistan gibi sistemlerin
"ne zaman dinlemeye baslayayim / ne zaman AI'yi durdurayim" kararini
vermesini saglar.

Bu projede iki farkli VAD yaklasimi karsilastirmali olarak sunulur:

1. EnergyVAD (basit/naive): sadece ses seviyesine (RMS/dB) bakar.
   Gurultuyu de "konusma" sanabilir - bu projenin gostermeye calistigi
   temel problem budur.

2. SileroVAD (akilli/ML tabanli): kucuk bir sinir agi (neural network)
   kullanarak sesin gercekten insan konusmasi karakterinde olup olmadigini
   ayirt eder. Gurultuye karsi cok daha dayaniklidir.
"""

import numpy as np


class EnergyVAD:
    """
    TERIM: 'Enerji esigi (energy threshold)' - sesin belirli bir
    desibel (dB) seviyesinin uzerine cikip cikmadigina bakan en basit
    VAD yontemi. Hizli ama gurultuyu ayirt edemez.
    """

    def __init__(self, threshold_db: float = -35.0, min_duration_ms: float = 300.0):
        self.threshold_db = threshold_db
        self.min_duration_ms = min_duration_ms

    def detect(self, audio: np.ndarray, sample_rate: int, win_ms=20, hop_ms=10):
        win = int(sample_rate * win_ms / 1000)
        hop = int(sample_rate * hop_ms / 1000)

        energies, times = [], []
        for start in range(0, len(audio) - win, hop):
            seg = audio[start:start + win]
            rms = np.sqrt(np.mean(seg ** 2))
            energies.append(rms)
            times.append(start / sample_rate)

        db = 20 * np.log10(np.array(energies) + 1e-8)
        times = np.array(times)
        above = db > self.threshold_db

        min_frames = int(self.min_duration_ms / hop_ms)
        segments = []
        consecutive = 0
        seg_start = None
        for i, is_above in enumerate(above):
            if is_above:
                if consecutive == 0:
                    seg_start = times[i]
                consecutive += 1
            else:
                if consecutive >= min_frames:
                    segments.append((seg_start, times[i]))
                consecutive = 0
        if consecutive >= min_frames:
            segments.append((seg_start, times[-1]))

        return segments


class SileroVAD:
    """
    TERIM: 'ML tabanli VAD' - onceden egitilmis kucuk bir sinir agi
    kullanarak konusma/gurultu ayrimi yapan yaklasim. Silero VAD,
    acik kaynak, hafif (birkac MB) ve CPU'da bile hizli calisan
    bir modeldir.
    """

    def __init__(self):
        from silero_vad import load_silero_vad
        self.model = load_silero_vad()

    def detect(self, audio: np.ndarray, sample_rate: int = 16000, threshold: float = 0.5):
        """
        threshold: 0.0-1.0 arasi hassasiyet degeri. Dusuk deger = daha hassas
        (daha kisik/uzak sesleri de "konusma" sayar, ama yanlis alarm riski artar).
        Varsayilan Silero degeri 0.5'tir.
        """
        import torch
        from silero_vad import get_speech_timestamps
        import librosa

        if sample_rate != 16000:
            audio = librosa.resample(
                audio.astype(np.float32), orig_sr=sample_rate, target_sr=16000
            )
            sample_rate = 16000

        wav = torch.from_numpy(audio.astype(np.float32))
        timestamps = get_speech_timestamps(
            wav, self.model, threshold=threshold,
            return_seconds=True, sampling_rate=sample_rate
        )
        return [(ts["start"], ts["end"]) for ts in timestamps]
