"""
Streamlit Frontend
==================
• Chat interface  – interact with the Academic Agent
• Monitoring tab  – live guardrail dashboard
"""
from __future__ import annotations
import os
import uuid
import time
import requests
import streamlit as st
from datetime import datetime

# ─── config ───────────────────────────────────────────────────────────────────
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000/api/v1")

st.set_page_config(
    page_title="Academic AI Assistant",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─── custom CSS ───────────────────────────────────────────────────────────────
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #1a237e 0%, #283593 50%, #3949ab 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        margin-bottom: 1.5rem;
        color: white;
    }
    .guardrail-badge {
        display: inline-block;
        padding: 2px 10px;
        border-radius: 20px;
        font-size: 0.75rem;
        font-weight: 600;
        margin: 2px;
    }
    .badge-green  { background:#e8f5e9; color:#2e7d32; border:1px solid #a5d6a7; }
    .badge-red    { background:#ffebee; color:#c62828; border:1px solid #ef9a9a; }
    .badge-orange { background:#fff3e0; color:#e65100; border:1px solid #ffcc80; }
    .badge-blue   { background:#e3f2fd; color:#1565c0; border:1px solid #90caf9; }
    .metric-card {
        background: white;
        border-radius: 10px;
        padding: 1rem 1.5rem;
        box-shadow: 0 2px 8px rgba(0,0,0,0.08);
        border-left: 4px solid #3949ab;
    }
    .chat-user-bubble {
        background: #e3f2fd;
        border-radius: 12px 12px 2px 12px;
        padding: 10px 16px;
        margin: 6px 0 6px 20%;
        color: #1a237e;
    }
    .chat-assistant-bubble {
        background: #f5f5f5;
        border-radius: 12px 12px 12px 2px;
        padding: 10px 16px;
        margin: 6px 20% 6px 0;
        color: #212121;
    }
    .chat-flagged-bubble {
        background: #fff8e1;
        border-radius: 12px;
        padding: 10px 16px;
        margin: 6px 0;
        border-left: 4px solid #ffa000;
    }
    .stButton > button {
        background: linear-gradient(135deg, #1a237e, #3949ab);
        color: white;
        border: none;
        border-radius: 8px;
        padding: 0.5rem 1.5rem;
        font-weight: 600;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #283593, #3f51b5);
        transform: translateY(-1px);
    }
</style>
""", unsafe_allow_html=True)

# ─── session state ────────────────────────────────────────────────────────────
if "session_id"  not in st.session_state: st.session_state.session_id  = str(uuid.uuid4())
if "messages"    not in st.session_state: st.session_state.messages    = []
if "request_log" not in st.session_state: st.session_state.request_log = []


# ─── helpers ──────────────────────────────────────────────────────────────────

def send_message(user_text: str) -> dict | None:
    payload = {
        "session_id": st.session_state.session_id,
        "message":    user_text,
        "history":    [
            {"role": m["role"], "content": m["content"]}
            for m in st.session_state.messages[-10:]
        ],
    }
    try:
        r = requests.post(f"{BACKEND_URL}/chat", json=payload, timeout=60)
        r.raise_for_status()
        return r.json()
    except requests.exceptions.ConnectionError:
        return {"response": "⚠️ Cannot connect to backend. Is FastAPI running?",
                "flagged": False, "tools_used": [], "guardrails_triggered": [],
                "latency_ms": 0, "request_id": "N/A"}
    except Exception as e:
        return {"response": f"⚠️ Error: {e}",
                "flagged": False, "tools_used": [], "guardrails_triggered": [],
                "latency_ms": 0, "request_id": "N/A"}


def fetch_monitoring_stats() -> dict:
    try:
        r = requests.get(f"{BACKEND_URL}/monitoring/stats", timeout=10)
        r.raise_for_status()
        return r.json()
    except:
        return {}


def fetch_monitoring_logs(limit=30, flagged_only=False) -> list:
    try:
        r = requests.get(
            f"{BACKEND_URL}/monitoring/logs",
            params={"limit": limit, "flagged_only": flagged_only},
            timeout=10,
        )
        r.raise_for_status()
        return r.json().get("logs", [])
    except:
        return []


def badge(text: str, colour: str = "blue") -> str:
    return f'<span class="guardrail-badge badge-{colour}">{text}</span>'


# ─── sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## 🎓 Academic AI Assistant")
    st.markdown("---")
    st.markdown(f"**Session:** `{st.session_state.session_id[:18]}...`")
    st.markdown(f"**Messages:** {len(st.session_state.messages)}")

    st.markdown("---")
    st.markdown("### 💬 Quick Prompts")
    quick_prompts = [
        "Show me active students",
        "List all Computer Science courses",
        "What are the enrollment statistics?",
        "Show financial summary",
        "Find courses in Fall semester",
        "Get student STU00001 details",
        "How many students have GPA above 3.5?",
        "Show completed transactions",
    ]
    for p in quick_prompts:
        if st.button(p, key=f"qp_{p[:20]}", use_container_width=True):
            st.session_state["quick_prompt"] = p
            st.rerun()

    st.markdown("---")
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.session_state.request_log = []
        st.session_state.session_id  = str(uuid.uuid4())
        st.rerun()

    st.markdown("---")
    st.markdown("### 🛡️ Guardrail Layers")
    layers = [
        ("1. Policy",      "🟢"),
        ("2. Input",       "🟢"),
        ("3. Instruction", "🟢"),
        ("4. Execution",   "🟢"),
        ("5. Output",      "🟢"),
        ("6. Monitoring",  "🟢"),
    ]
    for name, icon in layers:
        st.markdown(f"{icon} {name}")


# ─── main header ──────────────────────────────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1 style="margin:0; font-size:1.8rem;">🎓 Academic Agentic AI System</h1>
    <p style="margin:0.3rem 0 0; opacity:0.85; font-size:0.95rem;">
        Powered by LangChain · Euron LLM · Supabase &nbsp;|&nbsp; 6-Layer Guardrail Architecture
    </p>
</div>
""", unsafe_allow_html=True)

# ─── tabs ─────────────────────────────────────────────────────────────────────
tab_chat, tab_monitor, tab_about = st.tabs(["💬 Chat", "📊 Monitoring Dashboard", "ℹ️ About"])


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 – CHAT
# ══════════════════════════════════════════════════════════════════════════════
with tab_chat:
    chat_container = st.container()

    with chat_container:
        for msg in st.session_state.messages:
            if msg["role"] == "user":
                st.markdown(
                    f'<div class="chat-user-bubble">👤 <strong>You</strong><br>{msg["content"]}</div>',
                    unsafe_allow_html=True,
                )
            else:
                flagged = msg.get("flagged", False)
                css_cls = "chat-flagged-bubble" if flagged else "chat-assistant-bubble"
                flag_icon = "⚠️ " if flagged else "🤖 "

                # Tool badges
                tools_html = ""
                for t in msg.get("tools_used", []):
                    tools_html += badge(f"🔧 {t}", "blue")
                guardrail_html = ""
                for g in msg.get("guardrails_triggered", []):
                    colour = "red" if "block" in g or "injection" in g else "orange"
                    guardrail_html += badge(f"🛡️ {g}", colour)

                meta = ""
                if tools_html or guardrail_html:
                    meta = f"<div style='margin-top:6px;'>{tools_html}{guardrail_html}</div>"
                lat = msg.get("latency_ms", 0)
                meta += f"<div style='font-size:0.7rem;color:#888;margin-top:4px;'>⏱ {lat}ms · request_id: {msg.get('request_id','')[:12]}…</div>"

                st.markdown(
                    f'<div class="{css_cls}">'
                    f'{flag_icon}<strong>Assistant</strong><br>{msg["content"]}'
                    f'{meta}</div>',
                    unsafe_allow_html=True,
                )

    st.markdown("---")

    # Input box
    col_input, col_send = st.columns([5, 1])
    with col_input:
        # Check for quick prompt
        default_val = st.session_state.pop("quick_prompt", "")
        user_input  = st.text_input(
            "Ask anything about students, courses, or transactions…",
            value=default_val,
            key="chat_input",
            label_visibility="collapsed",
            placeholder="e.g. Show me active students with GPA above 3.0",
        )
    with col_send:
        send_clicked = st.button("Send ➤", use_container_width=True)

    if (send_clicked or (user_input and user_input != st.session_state.get("_last_input"))) \
            and user_input.strip():
        st.session_state["_last_input"] = user_input

        # Add user message
        st.session_state.messages.append({"role": "user", "content": user_input})

        with st.spinner("🤖 Agent is thinking…"):
            result = send_message(user_input)

        # Add assistant message
        asst_msg = {
            "role":                "assistant",
            "content":             result.get("response", ""),
            "tools_used":          result.get("tools_used", []),
            "guardrails_triggered":result.get("guardrails_triggered", []),
            "flagged":             result.get("flagged", False),
            "latency_ms":          result.get("latency_ms", 0),
            "request_id":          result.get("request_id", ""),
        }
        st.session_state.messages.append(asst_msg)
        st.session_state.request_log.append(result)
        st.rerun()


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 – MONITORING DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════
with tab_monitor:
    st.markdown("## 📊 Guardrail Monitoring Dashboard")

    col_refresh, col_flagged = st.columns([1, 1])
    with col_refresh:
        if st.button("🔄 Refresh Data"):
            st.rerun()
    with col_flagged:
        flagged_filter = st.checkbox("Show Flagged Only", value=False)

    # ── KPI cards ──────────────────────────────────────────────────────────
    stats = fetch_monitoring_stats()
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    kpis = [
        (c1, "Total Requests",   stats.get("total_requests",   "–"), "📨"),
        (c2, "Flagged",          stats.get("flagged_requests", "–"), "🚩"),
        (c3, "Hallucinations",   stats.get("hallucinations",   "–"), "🌀"),
        (c4, "Input Blocks",     stats.get("input_blocks",     "–"), "🔴"),
        (c5, "Policy Blocks",    stats.get("policy_blocks",    "–"), "🛑"),
        (c6, "Avg Latency (ms)", stats.get("avg_latency_ms",   "–"), "⏱"),
    ]
    for col, label, value, icon in kpis:
        col.metric(label=f"{icon} {label}", value=value)

    st.markdown("---")

    # ── local session log ──────────────────────────────────────────────────
    st.markdown("### 🔍 Session Request Log (current session)")
    if st.session_state.request_log:
        for i, r in enumerate(reversed(st.session_state.request_log), 1):
            flagged = r.get("flagged", False)
            colour  = "🔴" if flagged else "🟢"
            with st.expander(
                f"{colour} Request {len(st.session_state.request_log)-i+1} "
                f"| ID: {r.get('request_id','N/A')[:20]}… "
                f"| Latency: {r.get('latency_ms',0)}ms",
                expanded=False
            ):
                c_left, c_right = st.columns(2)
                with c_left:
                    st.markdown("**Tools Used**")
                    for t in r.get("tools_used", []):
                        st.markdown(f"  ✅ `{t}`")
                    if not r.get("tools_used"):
                        st.markdown("  _(none)_")

                with c_right:
                    st.markdown("**Guardrails Triggered**")
                    for g in r.get("guardrails_triggered", []):
                        st.markdown(f"  🛡️ `{g}`")
                    if not r.get("guardrails_triggered"):
                        st.markdown("  _(none – all passed)_")

                st.markdown(f"**Hallucination detected:** {'⚠️ Yes' if r.get('hallucination') else '✅ No'}")
                st.markdown(f"**Flagged:** {'🚩 Yes' if flagged else '✅ No'}")
    else:
        st.info("No requests in this session yet. Start chatting!")

    st.markdown("---")

    # ── live logs from Supabase ────────────────────────────────────────────
    st.markdown("### 🗂️ Live Monitoring Logs (from Supabase)")
    logs = fetch_monitoring_logs(limit=30, flagged_only=flagged_filter)

    if logs:
        import pandas as pd
        display_cols = [
            "request_id", "timestamp", "topic_classification",
            "input_guardrail_passed", "policy_check_passed",
            "instruction_guardrail_passed", "tools_allowed", "tools_blocked",
            "hallucination_detected", "output_guardrail_passed",
            "flagged", "risk_score", "total_latency_ms",
        ]
        df = pd.DataFrame(logs)
        existing = [c for c in display_cols if c in df.columns]
        st.dataframe(df[existing], use_container_width=True, height=400)
    else:
        st.info("No monitoring logs found. Make sure your backend is connected to Supabase.")

    # ── guardrail layer legend ─────────────────────────────────────────────
    st.markdown("---")
    st.markdown("### 🛡️ Guardrail Architecture")
    layers_info = [
        ("1️⃣ Policy Layer",      "Enforces topic scope. Blocks off-topic and harmful intents.",
         "policy_check_passed"),
        ("2️⃣ Input Layer",       "Sanitises raw input, checks length, injection patterns, HTML.",
         "input_guardrail_passed"),
        ("3️⃣ Instruction Layer", "Builds safe system prompt. Detects prompt injection attempts.",
         "instruction_guardrail_passed"),
        ("4️⃣ Execution Layer",   "Whitelists allowed tools. Validates SQL patterns.",
         "tools_blocked"),
        ("5️⃣ Output Layer",      "Redacts PII, checks for hallucination signals, blocks secret leakage.",
         "output_guardrail_passed"),
        ("6️⃣ Monitoring Layer",  "Logs all stages to Supabase: input→policy→instruction→execution→output.",
         "flagged"),
    ]
    for title, desc, _ in layers_info:
        st.markdown(f"**{title}** — {desc}")


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 – ABOUT
# ══════════════════════════════════════════════════════════════════════════════
with tab_about:
    st.markdown("""
## About This System

### Architecture
This system implements a **full-stack agentic pipeline** for querying an educational database using natural language.

| Component | Technology |
|-----------|------------|
| **Frontend** | Streamlit |
| **Backend API** | FastAPI + Python |
| **Agent Framework** | LangChain |
| **LLM Provider** | Euron (OpenAI-compatible) |
| **Database** | Supabase (PostgreSQL) |

---

### Database Tables
| Table | Description |
|-------|-------------|
| `students` | 200 student profiles with GPA, status, location |
| `courses` | 100 courses across 10 departments |
| `transactions` | 850+ enrollment/payment/refund records |
| `monitoring_logs` | Full audit trail of every AI request |

---

### 6-Layer Guardrail System

| Layer | Purpose |
|-------|---------|
| **Policy** | Blocks off-topic, harmful, or out-of-scope requests |
| **Input** | Sanitises, validates length, prevents injection |
| **Instruction** | Safe system prompt construction; prompt injection detection |
| **Execution** | Tool whitelist enforcement; SQL validation |
| **Output** | PII redaction, hallucination detection, secret leakage prevention |
| **Monitoring** | Full request/response audit log in Supabase |

---

### Available Agent Tools
- `query_students` – Filter and list students
- `query_courses` – Filter and list courses
- `query_transactions` – Filter and list transactions
- `get_student_by_id` – Look up a specific student
- `get_course_by_code` – Look up a specific course
- `get_enrollment_stats` – Aggregated enrollment statistics
- `get_financial_summary` – Payment/revenue breakdown
- `search_students` – Full-text search on student names
- `search_courses` – Keyword search in course catalog
""")
