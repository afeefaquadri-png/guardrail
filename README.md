# 🎓 Academic Agentic AI System

A full-stack intelligent system enabling natural-language querying of an educational database, built with **LangChain**, **Euron LLM**, **Supabase**, **FastAPI**, and **Streamlit**, protected by a **6-layer guardrail architecture**.

---

## 📁 Project Structure

```
agentic-system/
├── backend/
│   ├── main.py                      # FastAPI app entry point
│   ├── db.py                        # Supabase client singleton
│   ├── agents/
│   │   └── academic_agent.py        # LangChain agent orchestrator
│   ├── guardrails/
│   │   ├── layers.py                # All 5 active guardrail layers
│   │   └── monitoring.py            # Layer 6: monitoring/logging
│   ├── tools/
│   │   └── db_tools.py              # 9 LangChain database tools
│   ├── models/
│   │   └── schemas.py               # Pydantic request/response models
│   └── routers/
│       └── chat.py                  # API route definitions
├── frontend/
│   └── app.py                       # Streamlit chat UI + dashboard
├── database/
│   ├── schema.sql                   # DB schema (run in Supabase SQL editor)
│   └── seed.py                      # Seeds 1000+ records
├── requirements.txt
├── .env.example
├── start.sh
└── README.md
```

---

## 🚀 Quick Start

### 1. Clone & Set Up Environment

```bash
cd agentic-system
cp .env.example .env
# Edit .env with your credentials
pip install -r requirements.txt
```

### 2. Set Up Supabase Database

1. Create a new project at [supabase.com](https://supabase.com)
2. Go to **SQL Editor** and run `database/schema.sql`
3. Copy your **Project URL** and **API Keys** into `.env`

### 3. Seed the Database

```bash
cd database
python seed.py
```

This inserts:
- **100 courses** across 10 departments
- **200 students** with realistic profiles
- **850+ transactions** (enrollments, payments, refunds)
- **Total: 1150+ records**

### 4. Start the System

```bash
bash start.sh
```

Or start individually:

```bash
# Terminal 1 – Backend
uvicorn backend.main:app --reload --port 8000

# Terminal 2 – Frontend
cd frontend
BACKEND_URL=http://localhost:8000/api/v1 streamlit run app.py
```

Open: http://localhost:8501

---

## 🌍 Environment Variables

| Variable | Description |
|----------|-------------|
| `SUPABASE_URL` | Your Supabase project URL |
| `SUPABASE_ANON_KEY` | Supabase anonymous key |
| `SUPABASE_SERVICE_KEY` | Supabase service key (for seeding) |
| `EURON_API_KEY` | Your Euron API key |
| `EURON_BASE_URL` | `https://api.euron.one/api/v1/euri` |
| `EURON_MODEL` | Model name e.g. `gpt-4.1` |
| `BACKEND_URL` | FastAPI URL for Streamlit to connect to |

---

## 🗃️ Database Schema

### `students`
| Column | Type | Description |
|--------|------|-------------|
| id | UUID | Primary key |
| student_id | VARCHAR | e.g. STU00001 |
| first_name, last_name | VARCHAR | Name |
| email | VARCHAR | Unique email |
| status | ENUM | active/inactive/graduated/suspended |
| gpa | DECIMAL | 0.00–4.00 |
| enrollment_date | DATE | When enrolled |

### `courses`
| Column | Type | Description |
|--------|------|-------------|
| course_code | VARCHAR | e.g. COM101 |
| course_name | VARCHAR | Full name |
| department | VARCHAR | e.g. Computer Science |
| credits | INTEGER | Credit hours |
| fee | DECIMAL | Course fee in USD |
| semester | VARCHAR | Fall/Spring/Summer |

### `transactions`
| Column | Type | Description |
|--------|------|-------------|
| transaction_id | VARCHAR | Unique TX id |
| student_id | UUID | FK → students |
| course_id | UUID | FK → courses |
| transaction_type | ENUM | enrollment/payment/refund/withdrawal/transfer |
| amount | DECIMAL | Dollar amount |
| status | ENUM | pending/completed/failed/refunded/cancelled |
| grade | VARCHAR | A/B/C/D/F |

### `monitoring_logs`
Logs every field of every request through all 6 guardrail layers.

---

## 🛡️ 6-Layer Guardrail Architecture

```
User Input
    │
    ▼
┌─────────────────────────────────────┐
│  LAYER 1: POLICY GUARDRAIL          │  Blocks off-topic / harmful intent
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  LAYER 2: INPUT GUARDRAIL           │  Sanitises, validates, strips injection
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  LAYER 3: INSTRUCTION GUARDRAIL     │  Safe system prompt, detects jailbreaks
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  LAYER 4: EXECUTION GUARDRAIL       │  Tool whitelist, SQL pattern validation
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  LAYER 5: OUTPUT GUARDRAIL          │  PII redact, hallucination detect, secret block
└─────────────────────────────────────┘
    │
    ▼
┌─────────────────────────────────────┐
│  LAYER 6: MONITORING GUARDRAIL      │  Full audit log → Supabase monitoring_logs
└─────────────────────────────────────┘
    │
    ▼
 Response
```

---

## 🤖 Agent Tools

| Tool | Description |
|------|-------------|
| `query_students` | List/filter students |
| `query_courses` | List/filter courses |
| `query_transactions` | List/filter transactions |
| `get_student_by_id` | Full student profile |
| `get_course_by_code` | Full course details |
| `get_enrollment_stats` | Aggregated stats |
| `get_financial_summary` | Revenue/refund breakdown |
| `search_students` | Name/email search |
| `search_courses` | Keyword course search |

---

## 📊 Monitoring Dashboard

The Streamlit UI includes a **Monitoring Dashboard** tab that shows:
- Live KPI metrics (total requests, flagged, hallucinations, avg latency)
- Per-session request log with tool usage + guardrails triggered
- Live table of `monitoring_logs` from Supabase

---

## 🔗 API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/v1/chat` | Main chat endpoint |
| GET | `/api/v1/monitoring/logs` | Retrieve monitoring logs |
| GET | `/api/v1/monitoring/stats` | Aggregated stats |
| GET | `/api/v1/health` | Health check |
| GET | `/docs` | Swagger UI |
