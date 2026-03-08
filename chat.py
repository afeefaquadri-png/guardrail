"""FastAPI routes for chat and monitoring."""
from __future__ import annotations
import logging
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException
from schemas import ChatRequest, ChatResponse
from academic_agent import get_agent
from db import get_supabase
logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest) -> ChatResponse:
    """Main chat endpoint – runs the full agentic pipeline."""
    try:
        agent  = get_agent()
        result = agent.run(
            user_input=req.message,
            session_id=req.session_id,
            history=[m.model_dump() for m in req.history],
        )
        return ChatResponse(
            session_id=req.session_id,
            request_id=result["request_id"],
            response=result["response"],
            tools_used=result.get("tools_used", []),
            guardrails_triggered=result.get("guardrails_triggered", []),
            flagged=result.get("flagged", False),
            latency_ms=result.get("latency_ms", 0),
        )
    except Exception as exc:
        logger.exception(f"[Chat] Unhandled error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/monitoring/logs")
async def get_monitoring_logs(limit: int = 50, flagged_only: bool = False):
    """Retrieve recent monitoring logs for the dashboard."""
    try:
        sb = get_supabase()
        q  = sb.table("monitoring_logs").select("*").order("created_at", desc=True)
        if flagged_only:
            q = q.eq("flagged", True)
        res = q.limit(limit).execute()
        return {"logs": res.data, "count": len(res.data)}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/monitoring/stats")
async def get_monitoring_stats():
    """Aggregate stats for the monitoring dashboard — fetches all logs and computes in Python."""
    try:
        sb = get_supabase()
        # Fetch all logs with only the fields we need (use * to avoid schema cache issues)
        res = sb.table("monitoring_logs").select("*").execute()
        all_logs = res.data or []

        total        = len(all_logs)
        flagged      = sum(1 for l in all_logs if l.get("flagged"))
        hallucinated = sum(1 for l in all_logs if l.get("hallucination_detected"))
        input_blocks = sum(1 for l in all_logs if l.get("input_guardrail_passed") is False)
        policy_blocks= sum(1 for l in all_logs if l.get("policy_check_passed") is False)
        latencies    = [l["total_latency_ms"] for l in all_logs
                        if l.get("total_latency_ms") is not None]
        avg_latency  = round(sum(latencies) / len(latencies), 1) if latencies else 0

        return {
            "total_requests":   total,
            "flagged_requests": flagged,
            "hallucinations":   hallucinated,
            "input_blocks":     input_blocks,
            "policy_blocks":    policy_blocks,
            "avg_latency_ms":   avg_latency,
        }
    except Exception as exc:
        logger.exception(f"[Stats] Error: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/health")
async def health():
    return {"status": "ok"}
