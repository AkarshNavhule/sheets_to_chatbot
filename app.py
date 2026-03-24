import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "tools"))

from dotenv import load_dotenv
load_dotenv()

import streamlit as st
from fetch_sheet import fetch_sheet, parse_uploaded_file
from query_llm import build_system_prompt, query_llm

OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")

# ── Page config ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Sheets Chatbot",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────

st.markdown(
    """
    <style>
    /* Tighten sidebar padding */
    section[data-testid="stSidebar"] > div { padding-top: 1.5rem; }

    /* Welcome card */
    .welcome-card {
        background: #1e2130;
        border: 1px solid #2e3250;
        border-radius: 12px;
        padding: 2rem 2.5rem;
        margin: 2rem auto;
        max-width: 640px;
    }
    .welcome-card h1 { font-size: 2rem; margin-bottom: 0.25rem; }
    .welcome-card p  { color: #9ca3af; margin-bottom: 1.5rem; }
    .step {
        display: flex;
        align-items: flex-start;
        gap: 1rem;
        margin-bottom: 1rem;
    }
    .step-num {
        background: #3b5bdb;
        color: white;
        border-radius: 50%;
        width: 28px;
        height: 28px;
        min-width: 28px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-weight: 700;
        font-size: 0.85rem;
    }
    .step-text { color: #d1d5db; padding-top: 3px; }
    .step-text strong { color: #f9fafb; }

    /* Chip badges */
    .chip {
        display: inline-block;
        background: #2e3250;
        border-radius: 999px;
        padding: 2px 10px;
        font-size: 0.75rem;
        color: #9ca3af;
        margin: 2px 2px 0 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Constants ─────────────────────────────────────────────────────────────────

MODELS = [
    "google/gemini-2.5-flash",
    "google/gemini-2.5-flash-lite",
    "x-ai/grok-4.1-fast",
    "xiaomi/mimo-v2-flash",
]

# ── Session state init ────────────────────────────────────────────────────────

for key, default in {
    "messages": [],
    "sheet_info": None,
    "sheet_loaded": False,
    "model": MODELS[0],
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("## 📊 Sheets Chatbot")
    st.markdown("---")

    source = st.radio("Data source", ["🔗 Google Sheet URL", "📁 Upload File"], horizontal=True)

    sheet_url = ""
    uploaded_file = None

    if source == "🔗 Google Sheet URL":
        sheet_url = st.text_input(
            "Google Sheet URL",
            placeholder="https://docs.google.com/spreadsheets/d/...",
            help="Sheet must be shared as 'Anyone with link → Viewer'",
        )
    else:
        uploaded_file = st.file_uploader(
            "Upload CSV or Excel file",
            type=["csv", "xlsx", "xls"],
            help="Supports .csv, .xlsx, .xls",
        )

    model = st.selectbox("Model", MODELS, index=0)

    st.markdown("")

    if not OPENROUTER_API_KEY:
        st.warning("OPENROUTER_API_KEY not set in .env")

    load_clicked = st.button("Load", type="primary", use_container_width=True)

    if load_clicked:
        if not OPENROUTER_API_KEY:
            st.error("Set OPENROUTER_API_KEY in your .env file and restart the app.")
        elif source == "🔗 Google Sheet URL" and not sheet_url.strip():
            st.error("Please enter a Google Sheet URL.")
        elif source == "📁 Upload File" and uploaded_file is None:
            st.error("Please upload a file.")
        else:
            with st.spinner("Loading data..."):
                try:
                    if source == "🔗 Google Sheet URL":
                        info = fetch_sheet(sheet_url.strip())
                    else:
                        info = parse_uploaded_file(uploaded_file, uploaded_file.name)
                    st.session_state.sheet_info = info
                    st.session_state.sheet_loaded = True
                    st.session_state.messages = []
                    st.session_state.model = model
                except ValueError as e:
                    st.error(str(e))
                    st.session_state.sheet_loaded = False

    if st.session_state.sheet_loaded:
        info = st.session_state.sheet_info
        rows, cols = info["shape"]
        st.success(f"Loaded {rows:,} rows × {cols} columns")
        if info["truncated"]:
            st.warning(
                f"Sheet truncated to {rows:,} rows "
                f"({info['truncation_reason']}). "
                f"Original: {info['original_rows']:,} rows."
            )

        st.markdown("---")
        if st.button("Clear Chat", use_container_width=True):
            st.session_state.messages = []
            st.rerun()

    st.markdown("---")
    st.markdown(
        "<span class='chip'>openrouter.ai</span> "
        "<span class='chip'>Google Sheets CSV export</span>",
        unsafe_allow_html=True,
    )

# ── Main area ─────────────────────────────────────────────────────────────────

if not st.session_state.sheet_loaded:
    # Welcome screen
    st.markdown(
        """
        <div class="welcome-card">
          <h1>📊 Chat with your Google Sheet</h1>
          <p>Connect any spreadsheet and ask questions in plain English.</p>

          <div class="step">
            <div class="step-num">1</div>
            <div class="step-text">
              <strong>Paste your Google Sheet URL</strong> in the sidebar.<br>
              The sheet must be set to <em>Anyone with link → Viewer</em>.
            </div>
          </div>

          <div class="step">
            <div class="step-num">3</div>
            <div class="step-text">
              <strong>Choose a model</strong> and click <em>Load Sheet</em>.<br>
              Then start chatting below.
            </div>
          </div>

          <div class="step">
            <div class="step-num">💬</div>
            <div class="step-text">
              Ask anything — filters, aggregates, rankings, trends, comparisons.
            </div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

else:
    info = st.session_state.sheet_info

    # Sheet preview
    with st.expander(
        f"📋 Sheet Preview  —  {info['shape'][0]:,} rows × {info['shape'][1]} columns",
        expanded=False,
    ):
        st.dataframe(info["df"].head(20), use_container_width=True)

    st.markdown("---")

    # Render existing chat messages
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat input
    if prompt := st.chat_input("Ask anything about your sheet..."):
        # Show user message immediately
        with st.chat_message("user"):
            st.markdown(prompt)
        st.session_state.messages.append({"role": "user", "content": prompt})

        # Build full message list for the LLM
        system_prompt = build_system_prompt(info)
        full_messages = [
            {"role": "system", "content": system_prompt},
            *st.session_state.messages,
        ]

        # Query LLM and stream reply
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                try:
                    reply = query_llm(
                        messages=full_messages,
                        api_key=OPENROUTER_API_KEY,
                        model=st.session_state.model,
                    )
                    st.markdown(reply)
                    st.session_state.messages.append(
                        {"role": "assistant", "content": reply}
                    )
                except ValueError as e:
                    error_text = f"**Error:** {e}"
                    st.error(error_text)
