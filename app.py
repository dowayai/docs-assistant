"""FR-08: interfejs Streamlit."""
import tempfile
import time
from pathlib import Path

import streamlit as st

from src import config, rag, store
from src.ingest import SUPPORTED, load_file

st.set_page_config(page_title="Archiwista", layout="wide")

st.markdown(
    """
    <style>
    /* Повідомлення користувача — праворуч у вигляді компактної бульбашки */
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
        flex-direction: row-reverse;
        margin-left: auto;
        width: fit-content;
        max-width: 72%;
        background-color: #262936;
        border: 1px solid #383c4f;
        border-radius: 18px 18px 4px 18px;
        padding: 0.75rem 1rem;
        margin-bottom: 0.8rem;
    }

    /* Повідомлення асистента — ліворуч */
    div[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
        margin-right: auto;
        max-width: 82%;
        background-color: #181a20;
        border: 1px solid #2a2d37;
        border-radius: 18px 18px 18px 4px;
        padding: 0.9rem 1.15rem;
        margin-bottom: 1.1rem;
    }

    /* Капсули для джерел (popover) */
    div[data-testid="stChatMessage"] div[data-testid="stPopover"] > button {
        border-radius: 999px;
        padding: 0.2rem 0.75rem;
        font-size: 0.82rem;
        border: 1px solid #3a3f50;
        background-color: #20232d;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("Archiwista – asystent dokumentacji technicznej")

with st.sidebar:
    st.header("Dokumenty")
    files = st.file_uploader(
        "Wgraj pliki",
        type=[e.strip(".") for e in SUPPORTED],
        accept_multiple_files=True,
    )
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
    st.warning("Tryb demo: fragmenty dokumentów trafiają do zewnętrznego API")
    if not config.gemini_key():
        st.error("Brak klucza GEMINI_API_KEY (dodaj go w Secrets i zrestartuj aplikację).")

if "history" not in st.session_state:
    st.session_state.history = []

for i, turn in enumerate(st.session_state.history):
    with st.chat_message("user"):
        st.write(turn["q"])

    with st.chat_message("assistant"):
        st.write(turn["a"]["answer"])

        why = {
            "no_hits": "brak fragmentów w progu odległości",
            "gate": "odrzucone przez klasyfikator",
            "llm": "model uznał, że fragmenty nie zawierają odpowiedzi",
        }.get(turn["a"].get("refused_by"))
        if why:
            st.markdown(
                f"<span style='display:inline-block; padding:3px 10px; border-radius:12px; "
                f"background:#2d2224; color:#f28b82; font-size:0.82rem;'>⚠️ {why}</span>",
                unsafe_allow_html=True,
            )

        sources = turn["a"].get("sources", [])
        if sources:
            st.markdown("---")
            visible_cols = min(len(sources), 4)
            cols = st.columns([1] * visible_cols + [2])
            for idx, s in enumerate(sources):
                with cols[idx % visible_cols]:
                    with st.popover(f"📄 [{idx + 1}] {s['section']}"):
                        st.caption(f"**Plik:** {s['source']} | **Sekcja:** {s['section']}")
                        st.markdown(f"> {s['text']}")

if q := st.chat_input("Zadaj pytanie do dokumentacji"):
    t0 = time.time()
    try:
        res = rag.answer(q)
    except Exception as e:
        res = {"answer": f"Błąd modelu językowego: {e}", "sources": []}
    st.session_state.history.append({"q": q, "a": res})
    print(f"[NFR-07] latency={time.time() - t0:.2f}s sources={len(res['sources'])}")
    st.rerun()