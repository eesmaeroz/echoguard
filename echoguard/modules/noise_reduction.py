"""
noise_reduction.py
-------------------
Gurultu Temizleme Katmani (Noise Suppression Layer)

TERIM: "Noise Suppression" - mikrofon sinyalindeki istenmeyen arka plan
seslerini (trafik, ruzgar, statik vb.) azaltma islemi.

Bu modul, DeepFilterNet3 modelini kullanarak ham ses sinyalini temizler.
DeepFilterNet, konusma bandindaki (300-3000Hz) enerjiyi korumaya calisirken
gurultu karakterindeki (genelde daha genis bantli, duzensiz) enerjiyi bastirir.

Colab'daki torchaudio surum uyumsuzlugu icin bir uyumluluk yamasi (patch)
icerir - bu, DeepFilterNet'in eski torchaudio API'lerini (info/load/save)
bekleyip yeni surumde bulamamasindan kaynaklanan bilinen bir soruna cozumdur.
"""

import sys
import types
import numpy as np


class NoiseReducer:
    """
    DeepFilterNet3 tabanli gercek zamanli gurultu temizleyici.

    Kullanim:
        reducer = NoiseReducer()
        temiz_ses = reducer.process(gurultulu_ses_array, sample_rate=16000)
    """

    def __init__(self):
        self._patch_torchaudio_compat()
        self._load_model()

    def _patch_torchaudio_compat(self):
        """
        TERIM: 'Monkey patching' - bir kutuphanenin beklendigi ama mevcut
        olmayan bir fonksiyonunu/sinifini calisma zamaninda (runtime)
        gecici olarak "yerine koyma" teknigi.

        DeepFilterNet, eski bir torchaudio API'si (torchaudio.info/load/save
        ve torchaudio.backend.common.AudioMetaData) bekliyor. Guncel
        torchaudio surumlerinde bunlar kaldirilmis. Bu fonksiyon, soundfile
        kutuphanesini kullanarak ayni islevi goren yerine koyma (fake)
        fonksiyonlar olusturur.
        """
        import torch
        import torchaudio
        import soundfile as sf

        fake_module = types.ModuleType('torchaudio.backend.common')

        class AudioMetaData:
            pass

        fake_module.AudioMetaData = AudioMetaData
        sys.modules['torchaudio.backend.common'] = fake_module

        def fake_info(file, **kwargs):
            info = sf.info(file)
            meta = AudioMetaData()
            meta.sample_rate = info.samplerate
            meta.num_frames = info.frames
            meta.num_channels = info.channels
            return meta

        def fake_load(file, **kwargs):
            data, sr = sf.read(file, dtype="float32", always_2d=True)
            tensor = torch.from_numpy(data.T.copy())
            return tensor, sr

        def fake_save(file, src, sample_rate, **kwargs):
            arr = src.numpy() if isinstance(src, torch.Tensor) else np.asarray(src)
            if arr.ndim == 2:
                arr = arr.T
            sf.write(file, arr, sample_rate)

        torchaudio.info = fake_info
        torchaudio.load = fake_load
        torchaudio.save = fake_save

    def _load_model(self):
        from df.enhance import enhance, init_df
        self._enhance_fn = enhance
        self.model, self.df_state, _ = init_df()
        # TERIM: 'sample rate (sr)' - saniyede kac ses ornegi (sample)
        # alindigini gosteren deger. DeepFilterNet dahili olarak 48000 Hz
        # (48kHz) uzerinde calisir.
        self.model_sr = self.df_state.sr()

    def process(self, audio_array: np.ndarray, sample_rate: int) -> np.ndarray:
        """
        Ham ses dizisini alir, gurultusu azaltilmis halini dondurur.

        Parametreler:
            audio_array: 1 boyutlu (mono) numpy float32 dizisi, [-1, 1] araliginda
            sample_rate: audio_array'in orijinal ornekleme hizi (Hz)

        Dondurur:
            Ayni sample_rate'te, gurultusu azaltilmis numpy dizisi
        """
        import torch
        import librosa

        # Modelin bekledigi ornekleme hizina (48kHz) yukselt/dusur
        if sample_rate != self.model_sr:
            resampled = librosa.resample(
                audio_array.astype(np.float32),
                orig_sr=sample_rate,
                target_sr=self.model_sr,
            )
        else:
            resampled = audio_array.astype(np.float32)

        tensor = torch.from_numpy(resampled).unsqueeze(0)  # [1, T] sekline getir
        enhanced = self._enhance_fn(self.model, self.df_state, tensor)
        enhanced_np = enhanced.squeeze(0).numpy()

        # Orijinal ornekleme hizina geri dondur
        if sample_rate != self.model_sr:
            enhanced_np = librosa.resample(
                enhanced_np, orig_sr=self.model_sr, target_sr=sample_rate
            )

        return enhanced_np
