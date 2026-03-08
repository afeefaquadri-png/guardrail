"""
Monitoring Layer Guardrail
--------------------------
Logs every stage of a request lifecycle to the monitoring_logs table in Supabase.
"""
from __future__ import annotations
import logging
import uuid
from typing import Any, Dict, List, Optional

from db import get_supabase
from schemas import MonitoringLog

logger = logging.getLogger(__name__)


class MonitoringService:
    """Central sink that accumulates log fields and flushes to Supabase."""

    # Only send fields that are defined in the schema.sql
    ALLOWED_COLUMNS = {
        "session_id", "request_id",
        "user_input", "user_input_tokens",
        "input_guardrail_passed", "input_guardrail_reason",
        "policy_check_passed", "policy_violations", "topic_classification",
        "system_prompt_used", "instruction_guardrail_passed", "instruction_modifications",
        "tools_requested", "tools_allowed", "tools_blocked",
        "tool_execution_results", "sql_queries_generated", "sql_queries_executed",
        "llm_model", "llm_prompt_tokens", "llm_completion_tokens", "llm_response_raw",
        "output_guardrail_passed", "output_guardrail_reason",
        "hallucination_detected", "hallucination_details",
        "final_response", "response_tokens",
        "total_latency_ms", "guardrails_triggered", "risk_score",
        "flagged", "flag_reason",
    }

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.request_id = str(uuid.uuid4())
        self._data: Dict[str, Any] = {
            "session_id": session_id,
            "request_id": self.request_id,
        }

    # ── field setters (called from guardrail layers) ──────────────────────────
    def set_user_input(self, text: str, tokens: int = 0):
        self._data.update(user_input=text, user_input_tokens=tokens)

    def set_input_guardrail(self, passed: bool, reason: str = ""):
        self._data.update(input_guardrail_passed=passed, input_guardrail_reason=reason)

    def set_policy_check(self, passed: bool, violations: List[str] = None, topic: str = ""):
        self._data.update(
            policy_check_passed=passed,
            policy_violations=violations or [],
            topic_classification=topic,
        )

    def set_instruction_layer(self, system_prompt: str, passed: bool, modifications: str = ""):
        self._data.update(
            system_prompt_used=system_prompt,
            instruction_guardrail_passed=passed,
            instruction_modifications=modifications,
        )

    def set_tool_execution(self, requested: List[str], allowed: List[str],
                           blocked: List[str], results: Dict[str, Any],
                           sql_generated: List[str] = None,
                           sql_executed: List[str] = None):
        self._data.update(
            tools_requested=requested,
            tools_allowed=allowed,
            tools_blocked=blocked,
            tool_execution_results=results,
            sql_queries_generated=sql_generated or [],
            sql_queries_executed=sql_executed or [],
        )

    def set_llm_call(self, model: str, prompt_tokens: int,
                     completion_tokens: int, raw_response: str):
        self._data.update(
            llm_model=model,
            llm_prompt_tokens=prompt_tokens,
            llm_completion_tokens=completion_tokens,
            llm_response_raw=raw_response,
        )

    def set_output_guardrail(self, passed: bool, reason: str = "",
                             hallucination: bool = False,
                             hallucination_details: str = ""):
        self._data.update(
            output_guardrail_passed=passed,
            output_guardrail_reason=reason,
            hallucination_detected=hallucination,
            hallucination_details=hallucination_details,
        )

    def set_final_response(self, response: str, tokens: int = 0):
        self._data.update(final_response=response, response_tokens=tokens)

    def set_metrics(self, latency_ms: int, guardrails_triggered: List[str],
                    risk_score: float = 0.0, flagged: bool = False,
                    flag_reason: str = ""):
        self._data.update(
            total_latency_ms=latency_ms,
            guardrails_triggered=guardrails_triggered,
            risk_score=risk_score,
            flagged=flagged,
            flag_reason=flag_reason,
        )

    # ── flush ─────────────────────────────────────────────────────────────────
    def flush(self):
        """Write accumulated log record to Supabase monitoring_logs table."""
        try:
            sb = get_supabase()
            # Filter to only known schema columns (prevents 400 on unknown fields)
            safe_data = {k: v for k, v in self._data.items() if k in self.ALLOWED_COLUMNS}
            # Truncate long text fields to prevent row size issues
            for field in ("system_prompt_used", "llm_response_raw", "final_response", "user_input"):
                if field in safe_data and isinstance(safe_data[field], str):
                    safe_data[field] = safe_data[field][:3000]
            sb.table("monitoring_logs").insert(safe_data).execute()
            logger.info(f"[Monitor] flushed request_id={self.request_id}")
        except Exception as exc:
            logger.error(f"[Monitor] flush failed: {exc}")

    def get_request_id(self) -> str:
        return self.request_id
