import streamlit as st
import tempfile
import os
import pandas as pd
import plotly.express as px
from parser import extract_text_with_pages, chunk_pages
from citation import CitationEngine

st.set_page_config(page_title="ReportSense AI", page_icon="📊", layout="wide", initial_sidebar_state="expanded")

# ---------- Custom CSS ----------
st.markdown("""
<style>
    .stApp { background-color: #0A1628; color: #FFFFFF; }
    h1, h2, h3, h4 { color: #FFD700 !important; }
    .stButton > button { background-color: #FFD700; color: #0A1628; font-weight: bold; border-radius: 8px; border: none; width: 100%;}
    .stButton > button:hover { background-color: #FFC107; color: #0A1628; }
    .metric-card { background: linear-gradient(145deg, #12233F, #0F1C33); padding: 20px; border-radius: 14px; border-left: 5px solid #FFD700; box-shadow: 0 4px 12px rgba(0,0,0,0.3); text-align: center; margin-bottom: 20px;}
    .share-card { background: #0A1628; border: 2px solid #FFD700; border-radius: 16px; padding: 28px; text-align: center; box-shadow: 0 8px 24px rgba(255, 215, 0, 0.15); margin-top: 20px;}
    .disclaimer { background: #1A2A44; padding: 12px 16px; border-radius: 8px; font-size: 0.85rem; color: #AAAAAA; border-left: 4px solid #FFD700; }
    .insight-box { background: #12233F; padding: 14px 18px; border-radius: 10px; margin-bottom: 10px; border-left: 4px solid #00C853; }
</style>
""", unsafe_allow_html=True)

# ---------- Helper Function ----------
def parse_financial_string(val_str):
    if val_str == "N/A" or not isinstance(val_str, str): return 0.0
    clean_str = val_str.replace("₦", "").replace("N", "").replace("NGN", "").replace(",", "").replace(" ", "").upper()
    multiplier = 1
    if "B" in clean_str or "BILLION" in clean_str:
        multiplier = 1_000_000_000; clean_str = clean_str.replace("B", "").replace("BILLION", "")
    elif "M" in clean_str or "MILLION" in clean_str:
        multiplier = 1_000_000; clean_str = clean_str.replace("M", "").replace("MILLION", "")
    try: return float(clean_str) * multiplier
    except ValueError: return 0.0

# ---------- Session State ----------
if "engine" not in st.session_state: st.session_state.engine = None
if "mode" not in st.session_state: st.session_state.mode = "Investor"
if "language" not in st.session_state: st.session_state.language = "English"
if "messages" not in st.session_state: st.session_state.messages = []

# ---------- Sidebar ----------
with st.sidebar:
    st.title("ReportSense AI")
    st.caption("by Victor Tobiloba • Ilorin, Nigeria")
    
    gemini_api_key = st.text_input("Gemini API Key", type="password", value="")
    
    st.session_state.mode = st.radio("Mode", ["Investor", "Study"], horizontal=True)
    st.session_state.language = st.selectbox("Language", ["English", "Pidgin"])
    
    st.markdown("---")
    st.markdown("### Upload PDF")
    uploaded_file = st.file_uploader("Company Report or Textbook", type=["pdf"])
    
    if uploaded_file:
        with st.spinner("Reading PDF page by page..."):
            with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
                tmp.write(uploaded_file.read())
                tmp_path = tmp.name
            
            pages = extract_text_with_pages(tmp_path)
            chunks = chunk_pages(pages)
            
            engine = CitationEngine()
            engine.build_index(chunks)
            st.session_state.engine = engine
            st.session_state.messages = [] # CLEAR CHAT ON NEW UPLOAD
            
            os.unlink(tmp_path)
            st.success(f"Loaded {len(pages)} pages • {len(chunks)} chunks")
    
    st.markdown("---")
    st.markdown('<div class="disclaimer">Educational tool only.<br>Verify every number with the original PDF.<br>Not investment advice.</div>', unsafe_allow_html=True)

# ---------- Main Content ----------
st.title("ReportSense AI")
st.markdown(f"**Current Mode:** {st.session_state.mode} &nbsp;&nbsp;|&nbsp;&nbsp; **Language:** {st.session_state.language}")

if st.session_state.engine is None:
    st.info("👈 Upload a PDF on the left to get started.")
    st.stop()

# =========================================================
# INVESTOR MODE
# =========================================================
if st.session_state.mode == "Investor":
    st.subheader("Report Analysis")
    
    metrics = st.session_state.engine.extract_financial_metrics()
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown(f'''<div class="metric-card"><h4 style="margin:0; color:#AAA;">Revenue</h4><h2 style="margin:8px 0; color:#00C853; font-size: 1.8rem;">{metrics["revenue"]["value"]}</h2><small style="color:#FFD700;">Page {metrics["revenue"]["page"]}</small></div>''', unsafe_allow_html=True)
    with col2:
        st.markdown(f'''<div class="metric-card"><h4 style="margin:0; color:#AAA;">Net Profit</h4><h2 style="margin:8px 0; color:#00C853; font-size: 1.8rem;">{metrics["profit"]["value"]}</h2><small style="color:#FFD700;">Page {metrics["profit"]["page"]}</small></div>''', unsafe_allow_html=True)
    with col3:
        st.markdown(f'''<div class="metric-card"><h4 style="margin:0; color:#AAA;">Risk Flag</h4><h2 style="margin:8px 0; color:#FF1744; font-size: 1.5rem;">{metrics["risk"]["value"]}</h2><small style="color:#FFD700;">Page {metrics["risk"]["page"]}</small></div>''', unsafe_allow_html=True)
    
    # Chart
    rev_num = parse_financial_string(metrics["revenue"]["value"])
    prof_num = parse_financial_string(metrics["profit"]["value"])
    if rev_num > 0 or prof_num > 0:
        chart_data = pd.DataFrame({"Metric": ["Revenue", "Net Profit"], "Amount": [rev_num, prof_num]})
        fig = px.bar(chart_data, x="Metric", y="Amount", text="Amount", color="Metric", color_discrete_map={"Revenue": "#FFD700", "Net Profit": "#00C853"})
        fig.update_traces(texttemplate='%{text:,.0f}', textposition='outside')
        fig.update_layout(plot_bgcolor="rgba(0,0,0,0)", paper_bgcolor="rgba(0,0,0,0)", font_color="white", showlegend=False, yaxis_title="Amount (₦)", xaxis_title="", margin=dict(t=20, b=20, l=20, r=20))
        st.plotly_chart(fig, use_container_width=True)

    # Chat Interface
    st.markdown("---")
    st.markdown("### 💬 Chat with the Report")
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask a question about the report..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Analyzing document..."):
                answer = st.session_state.engine.answer_with_citations(prompt, language=st.session_state.language, api_key=gemini_api_key, history=st.session_state.messages[:-1])
                st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})

    # Dynamic Mermaid Diagram
    st.markdown("### 🗺️ AI Process Flow Diagram")
    if st.button("Generate Process Flow"):
        with st.spinner("AI is drawing the diagram..."):
            last_query = st.session_state.messages[-1]["content"] if st.session_state.messages else "Summarize this document"
            mermaid_code = st.session_state.engine.generate_dynamic_mermaid(last_query, gemini_api_key)
            st.code(mermaid_code, language="mermaid")
            st.caption("Copy the code above and paste it on [mermaid.live](https://mermaid.live) to see the visual diagram.")

# =========================================================
# STUDY MODE
# =========================================================
else:
    st.subheader("Study Mode")
    
    st.markdown("### 💬 Chat with the Textbook")
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("Ask a question about the textbook..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            with st.spinner("Thinking..."):
                answer = st.session_state.engine.answer_with_citations(prompt, language=st.session_state.language, api_key=gemini_api_key, history=st.session_state.messages[:-1])
                st.markdown(answer)
        st.session_state.messages.append({"role": "assistant", "content": answer})

    st.markdown("---")
    col_a, col_b = st.columns(2)
    
    with col_a:
        if st.button("👨‍🏫 Generate Simple Explanation"):
            if st.session_state.messages:
                last_q = [m["content"] for m in st.session_state.messages if m["role"] == "user"][-1]
                with st.spinner("Teacher is thinking..."):
                    expl = st.session_state.engine.generate_explanation(last_q, gemini_api_key)
                    st.success(expl)
            else:
                st.warning("Ask a question in the chat first!")
                
    with col_b:
        if st.button("📝 Create Exam Summary"):
            with st.spinner("Summarizing textbook..."):
                summary = st.session_state.engine.generate_exam_summary(gemini_api_key)
                st.success(summary)

# =========================================================
# PORTFOLIO (Common)
# =========================================================
st.markdown("---")
st.subheader("📈 Simple Portfolio Calculator")
col_a, col_b, col_c = st.columns(3)
shares = col_a.number_input("Number of Shares", min_value=0, value=100)
buy_price = col_b.number_input("Buy Price (₦)", min_value=0.0, value=25.0, format="%.2f")
current_price = col_c.number_input("Current Price (₦)", min_value=0.0, value=31.50, format="%.2f")

if shares > 0:
    pnl = (current_price - buy_price) * shares
    color = "#00C853" if pnl >= 0 else "#FF1744"
    st.markdown(f"**Unrealized Profit/Loss:** <span style='color:{color}; font-size:1.5rem; font-weight:bold;'>₦{pnl:,.2f}</span>", unsafe_allow_html=True)

st.markdown("")
st.markdown('<div class="disclaimer">Educational tool only. Verify all numbers with the original PDF. Not investment advice.</div>', unsafe_allow_html=True)