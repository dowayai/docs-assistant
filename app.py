"""FR-08: interfejs Streamlit."""
import tempfile
import time
from pathlib import Path

import streamlit as st

from src import config, rag, store
from src.llm_providers import DailyQuotaExceeded
from src.ingest import SUPPORTED, load_file

st.set_page_config(page_title="Archiwista", layout="wide")
st.title("Archiwista – asystent dokumentacji technicznej")

with st.sidebar:
    st.header("Dokumenty")
    files = st.file_uploader("Wgraj pliki", type=[e.strip(".") for e in SUPPORTED],
                             accept_multiple_files=True)
    if st.button("Indeksuj") and files:
        total = 0
        for f in files:
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / f.name
                p.write_bytes(f.getvalue())
                try:
                    total += store.add_chunks(load_file(p))
                except ValueError as e:
                    st.error(str(e))
        st.success(f"Dodano/zaktualizowano fragmentów: {total}")
    st.caption(f"Fragmentów w bazie: {store.collection().count()}")
    st.warning("Pytania i fragmenty dokumentów są wysyłane do zewnętrznego API (Gemini). Nie wgrywaj poufnych dokumentów.")
    if not config.gemini_key():
        st.error("Brak klucza GEMINI_API_KEY (dodaj go w Secrets i zrestartuj aplikację).")

if "history" not in st.session_state:
    st.session_state.history = []

for i, turn in enumerate(st.session_state.history):
    st.chat_message("user").write(turn["q"])
    with st.chat_message("assistant"):
        st.write(turn["a"]["answer"])
        why = {"no_hits": "brak fragmentów w progu odległości", "gate": "odrzucone przez klasyfikator",
               "llm": "model uznał, że fragmenty nie zawierają odpowiedzi"}.get(turn["a"].get("refused_by"))
        if why:
            st.caption(f"Powód odmowy: {why}")
        for n, s in enumerate(turn["a"]["sources"], 1):
            with st.expander(f"[{n}] {s['source']} – {s['section']}"):
                st.write(s["text"])

if q := st.chat_input("Zadaj pytanie do dokumentacji"):
    t0 = time.time()
    try:
        res = rag.answer(q)
    except DailyQuotaExceeded:
        res = {"answer": "Dzienny limit zapytań do modelu został wyczerpany. Spróbuj ponownie później.", "sources": []}
    except Exception as e:  # np. brak klucza API albo przekroczony limit
        res = {"answer": f"Błąd modelu językowego: {e}", "sources": []}
    st.session_state.history.append({"q": q, "a": res})
    print(f"[NFR-07] latency={time.time() - t0:.2f}s sources={len(res['sources'])}")
    st.rerun()
