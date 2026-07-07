# EchoGuard - Dockerfile
#
# TERIM: "Docker / container (konteyner)" - bir uygulamayi, tum
# bagimliliklariyla (Python surumu, kutuphaneler, sistem araclari)
# birlikte tek bir "kutuya" paketleyip, herhangi bir bilgisayarda
# (kurulum farki olmadan) ayni sekilde calistirmayi saglayan teknoloji.
#
# Kullanim:
#   docker build -t echoguard .
#   docker run -p 8501:8501 echoguard
#   Tarayicida: http://localhost:8501

FROM python:3.11-slim

# Sistem bagimliliklari:
#  - build-essential + curl: Rust/DeepFilterNet derlemesi icin
#  - libsndfile1: soundfile kutuphanesi icin
#  - ffmpeg: bazi ses formatlari icin
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    libsndfile1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Rust kurulumu (DeepFilterNet derlemesi icin gerekli)
RUN curl https://sh.rustup.rs -sSf | sh -s -- -y
ENV PATH="/root/.cargo/bin:${PATH}"

WORKDIR /app

# Once sadece requirements.txt kopyala - Docker'in katman (layer) onbellegini
# (cache) verimli kullanmasi icin (kod degisse bile bagimliliklar
# tekrar kurulmaz, sadece requirements.txt degisirse kurulur)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Simdi geri kalan proje dosyalarini kopyala
COPY . .

EXPOSE 8501

# Streamlit'in konteyner icinde dogru calismasi icin gerekli ayarlar
ENV STREAMLIT_SERVER_HEADLESS=true
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0

CMD ["streamlit", "run", "app.py"]
