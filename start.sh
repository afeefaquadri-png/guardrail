#!/bin/bash
# ─── Start both backend (FastAPI) and frontend (Streamlit) ───────────────────
set -e

echo "============================================"
echo "  Academic Agentic System – Startup Script  "
echo "============================================"

# Check .env exists
if [ ! -f .env ]; then
  echo "⚠️  .env file not found. Copying from .env.example..."
  cp .env.example .env
  echo "   → Please edit .env with your actual credentials and re-run."
  exit 1
fi

# Install deps if needed
if ! python -c "import fastapi" 2>/dev/null; then
  echo "📦 Installing Python dependencies..."
  pip install -r requirements.txt
fi

echo ""
echo "▶ Starting FastAPI backend on http://localhost:8000 ..."
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!

sleep 2

echo "▶ Starting Streamlit frontend on http://localhost:8501 ..."
cd frontend
BACKEND_URL=http://localhost:8000/api/v1 streamlit run app.py --server.port 8501 &
FRONTEND_PID=$!

echo ""
echo "✅ System running!"
echo "   Frontend : http://localhost:8501"
echo "   Backend  : http://localhost:8000"
echo "   API Docs : http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop all services."

# Wait for either process to exit
wait $BACKEND_PID $FRONTEND_PID
