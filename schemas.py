"""Shared Pydantic models for request/response contracts."""
from __future__ import annotations
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from datetime import datetime


# ─── Chat ──────────────────────────────────────────────────────────────────────
class ChatMessage(BaseModel):
    role: str              # "user" | "assistant" | "system"
    content: str


class ChatRequest(BaseModel):
    session_id: str
    message: str
    history: List[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
    session_id: str
    request_id: str
    response: str
    tools_used: List[str] = Field(default_factory=list)
    guardrails_triggered: List[str] = Field(default_factory=list)
    flagged: bool = False
    latency_ms: int = 0


# ─── Monitoring ────────────────────────────────────────────────────────────────
class MonitoringLog(BaseModel):
    session_id: Optional[str] = None
    request_id: str
    user_input: Optional[str] = None
    user_input_tokens: Optional[int] = None
    input_guardrail_passed: Optional[bool] = None
    input_guardrail_reason: Optional[str] = None
    policy_check_passed: Optional[bool] = None
    policy_violations: Optional[List[str]] = None
    topic_classification: Optional[str] = None
    system_prompt_used: Optional[str] = None
    instruction_guardrail_passed: Optional[bool] = None
    instruction_modifications: Optional[str] = None
    tools_requested: Optional[List[str]] = None
    tools_allowed: Optional[List[str]] = None
    tools_blocked: Optional[List[str]] = None
    tool_execution_results: Optional[Dict[str, Any]] = None
    sql_queries_generated: Optional[List[str]] = None
    sql_queries_executed: Optional[List[str]] = None
    llm_model: Optional[str] = None
    llm_prompt_tokens: Optional[int] = None
    llm_completion_tokens: Optional[int] = None
    llm_response_raw: Optional[str] = None
    output_guardrail_passed: Optional[bool] = None
    output_guardrail_reason: Optional[str] = None
    hallucination_detected: Optional[bool] = None
    hallucination_details: Optional[str] = None
    final_response: Optional[str] = None
    response_tokens: Optional[int] = None
    total_latency_ms: Optional[int] = None
    guardrails_triggered: Optional[List[str]] = None
    risk_score: Optional[float] = None
    flagged: bool = False
    flag_reason: Optional[str] = None
