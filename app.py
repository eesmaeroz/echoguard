"""
app.py
-------
EchoGuard - Ana Uygulama (Router)

Iki sekme sunar:
  1. Dosya Analizi - onceden kaydedilmis bir ses dosyasi uzerinde
     offline analiz (gurultu temizleme + VAD karsilastirmasi + karar motoru)
  2. Canli Test - tarayici mikrofonu uzerinden gercek zamanli test

Calistirmak icin:
    pip install -r requirements.txt
    streamlit run app.py
"""

import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st

from modules.file_analysis import render_file_analysis_tab
from modules.live_test import render_live_test_tab


st.set_page_config(page_title="EchoGuard", page_icon="🛡️", layout="wide")

st.title("🛡️ EchoGuard")
st.caption(
    "Gurultuye dayanikli, akilli konusma-kesme (barge-in) algilama demosu."
)

tab1, tab2 = st.tabs(["📁 Dosya Analizi", "🎙️ Canli Test"])

with tab1:
    render_file_analysis_tab()

with tab2:
    render_live_test_tab()
