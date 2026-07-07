# 🛡️ EchoGuard

**Gurultuye dayanikli, akilli konusma-kesme (barge-in) algilama sistemi.**

Gercek zamanli sesli asistanlarin / cagri merkezi botlarinin en zor
problemlerinden birini cozmeye calisan bir demo/portfolyo projesi:
*"AI konusurken, gercekten bir insan mi araya girdi, yoksa sadece gurultu mu
oldu?"*

Bu proje su ucuncu katmani bir araya getirir:
1. **Gurultu Temizleme** (DeepFilterNet3) - mikrofon sinyalini iyilestirir
2. **VAD (Voice Activity Detection)** - iki farkli yontemi (basit esik vs
   Silero VAD) karsilastirmali olarak sunar
3. **Karar Motoru (Decision Engine)** - debounce mantigiyla, "gercekten
   kesildi mi yoksa yanlis alarm miydi" ayrimini yapar

---

## Ekran Goruntusu / Demo

Streamlit dashboard'u, yuklenen bir ses dosyasi uzerinde:
- Orijinal vs temizlenmis ses karsilastirmasi (enerji grafigi)
- Iki VAD yonteminin bulduğu konusma segmentlerinin yan yana karsilastirmasi
- AI'nin "konusuyor / kesme suphesi / kullanici konusuyor" durumlari
  arasinda nasil gectigini gosteren bir zaman cizelgesi (timeline)

sunar.

---

## Kurulum ve Calistirma

```bash
# 1. Sanal ortam olustur (onerilir)
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. Bagimliliklari kur
pip install -r requirements.txt

# Not: DeepFilterNet, Rust derleyicisi gerektirir.
# Kurulu degilse: https://rustup.rs adresinden kurabilirsin
# (Linux/Mac: curl https://sh.rustup.rs -sSf | sh)

# 3. Dashboard'u baslat
streamlit run app.py
```

Tarayicida `http://localhost:8501` acilacak. Sol menuden bir `.wav`
dosyasi yukleyip test edebilirsin (ornek dosyalar `sample_audio/`
klasorunde).

---

## Proje Yapisi

```
echoguard/
├── app.py                    # Streamlit dashboard (ana uygulama)
├── modules/
│   ├── noise_reduction.py    # DeepFilterNet sarmalayicisi
│   ├── vad.py                 # EnergyVAD + SileroVAD siniflari
│   └── decision_engine.py    # Debounce tabanli durum makinesi
├── sample_audio/              # Test icin ornek ses dosyalari
├── requirements.txt
└── README.md
```

---

## Terimler Sozlugu (Glossary)

| Terim | Aciklama |
|---|---|
| **VAD (Voice Activity Detection)** | Bir ses sinyalinde "insan konusmasi var mi yok mu" karari veren sistem. |
| **Barge-in** | Kullanicinin, AI/sistem konusurken araya girip konusmaya baslamasi. |
| **Debounce** | Kisa/ani bir sinyal degisimini hemen "gercek olay" saymadan once, belirli bir sure boyunca sinyalin surekliligini bekleme teknigi. Yanlis alarmlari (false positive) azaltir. |
| **RMS (Root Mean Square)** | Bir ses parcasinin ortalama enerjisini/yuksekligini olcen istatistiksel deger. |
| **dB (Desibel)** | Ses seviyesini logaritmik olcekte ifade eden birim. |
| **Sample rate / Ornekleme hizi** | Saniyede kac ses orneginin (sample) alindigini gosteren deger (ornegin 16000 Hz = 16kHz). |
| **Chunk / Frame (kare)** | Sesin isleme icin bolundugu kucuk zaman dilimleri (bu projede 20ms). |
| **Sliding window (kayan pencere)** | Yeni bir kareyi islerken, oncesinden belirli bir miktar gecmis veriyi (baglam) de birlikte kullanma teknigi - baglam kaybini onler. |
| **Noise Suppression / Denoising** | Ses sinyalindeki istenmeyen arka plan gurultusunu azaltma islemi. |
| **AEC (Acoustic Echo Cancellation)** | Sistemin kendi cikardigi sesin (ornegin AI'nin TTS cikisi) mikrofona geri donup "yankı" olarak algilanmasini onleme teknigi. Bu projede dogrudan uygulanmamistir, gelecek gelistirme onerisidir. |
| **State machine (durum makinesi)** | Sistemin her an belirli bir "durumda" oldugu ve olaylara gore baska bir duruma gectigi tasarim modeli. |
| **Confidence threshold** | Bir kararin (ornegin "bu konusma") ne kadar "emin" olundugunu belirten esik deger. |
| **Monkey patching** | Bir kutuphanenin beklenen ama mevcut olmayan bir fonksiyonunu/sinifini, calisma zamaninda gecici olarak yerine koyma teknigi. |

---

## Test Calistirma

Proje, `pytest` ile yazilmis otomatik testler icerir:

```bash
# Hizli testler (model indirmez, saniyeler icinde biter)
pytest -m "not slow"

# Tum testler (model gerektiren entegrasyon testleri dahil, ~1-2 dakika)
pytest
```

`tests/test_decision_engine.py` ve `tests/test_vad.py` - hizli birim
testleri. `tests/test_integration.py` - DeepFilterNet/Silero VAD modelini
gercekten yukleyip calistiran, daha yavas entegrasyon testleri
(`@pytest.mark.slow` ile isaretli).

## Docker ile Calistirma

```bash
docker build -t echoguard .
docker run -p 8501:8501 echoguard
```

veya:

```bash
docker-compose up
```

**Durust not:** Bu Dockerfile, gelistirme ortaminda Docker kurulu
olmadigi icin fiilen build edilip test edilememistir. Mantik/sozdizimi
standart olmasi beklenir ama ilk calistirmada (ozellikle konteyner
icinde Rust kurulumunun suresi/uyumlulugu ile ilgili) kucuk duzeltmeler
gerekebilir.



`app.py` icindeki **"🎙️ Canli Test"** sekmesi, tarayici mikrofonunu
kullanarak gercek zamanli test yapmani saglar:

1. Sekmeye gec, **START** butonuna bas, tarayicinin mikrofon iznini onayla
2. **Normal konus** -> durum yesilden ("AI KONUSUYOR") kirmiziya
   ("KULLANICI KONUSUYOR") gecmeli
3. **Masaya vur / oksur / gurultu yap** -> eger sistem dogru calisiyorsa,
   durum yesilde kalmali (gurultu goz ardi edilmeli)

**Onemli/durust not:** Bu ozellik `streamlit-webrtc` kutuphanesiyle
kurulmustur ve mimarisi dogrudur (hafif callback + ayri isleme donguşu),
ancak **gercek mikrofon uzerinde ucdan uca test edilmemistir** (gelistirme
ortaminda mikrofon erisimi yoktu). Ilk calistirmada asagidaki gibi kucuk
sorunlarla karsilasabilirsin:
- Tarayici uyumluluk sorunlari (Chrome'da en iyi calisir)
- Gecikme (latency) ayarlanmasi gerekebilir (`CHUNK_SAMPLES` degeri
  `modules/live_test.py` icinde degistirilebilir)
- Gurultu temizleme (DeepFilterNet) canli modda acilirsa belirgin
  gecikme yaratabilir - once kapali (`apply_denoise=False`) test etmen
  onerilir

Bu kismi calistirip sonuclari gozlemleyerek ince ayar yapman, projenin
dogal bir sonraki adimidir.

### AI Konusma Simulasyonu (TTS)

Ayni sekmede, `pyttsx3` (offline, ucretsiz TTS) ile bir metni AI'nin
"soylemesini" saglayabilir, bu ses calarken mikrofona konusarak barge-in
senaryosunu daha gercekci test edebilirsin.

**Durust sinirlama:** Bu demo, tespit edilen kesintiye gore **sesi
otomatik durdurmuyor** - sadece durum degisimini (AI KONUSUYOR / KESME
SUPHESI / KULLANICI KONUSUYOR) ekranda gosteriyor. Gercek bir production
sisteminde, bu durum bilgisiyle ses oynatici (audio player) da programatik
olarak durdurulur - bu, bir sonraki dogal gelistirme adimidir (tarayici
JS kontrolu ya da ozel bir Streamlit component'i gerektirir).

## Bilinen Sinirlamalar ve Gelecek Gelistirmeler

- **AEC (yanki iptali) henuz eklenmedi.** Eger sistem kendi sesini
  (TTS ciktisini) mikrofonda duyuyorsa, bu proje su an icin bunu
  gurultu olarak ele aliyor, ozel bir yanki iptali yapmiyor.
- **Gercek zamanli mikrofon destegi eklenebilir** (`streamlit-webrtc`
  paketiyle), su an dosya yukleme uzerinden calisiyor.
- **Cok agresif/impulsif gurultu turlerinde** (ani, genis bantli
  patlamalar) gurultu temizleme sinirli kalabiliyor - bu, projenin
  test surecinde gozlemlenen gercek bir bulgu.

---

## Neden Bu Proje?

Bu proje, gercek zamanli sesli AI sistemlerinde siklikla karsilasilan
"gurultu ile gercek konusmayi ayirt etme" problemini, uctan uca
(end-to-end) bir mimari ile ele alir: sinyal isleme (DSP), makine
ogrenmesi tabanli VAD, ve olay-tabanli karar mantigi bir arada
calisir. Ses/konusma isleme, gercek zamanli sistem tasarimi ve
pratik muhendislik trade-off'lari (kalite vs hiz, agresiflik vs
guvenilirlik) uzerine calismak isteyenler icin baslangic noktasi
olarak tasarlanmistir.
