"""
Agentic Orchestrator
====================
Wires together all guardrail layers + LangChain OpenAI agent (via Euron endpoint).

NOTE: Euron's API does not support the 'tool' role message format used by
create_openai_tools_agent. We use create_openai_functions_agent instead, which
uses function_call / function role messages that Euron supports correctly.
"""
from __future__ import annotations
import os
import time
import logging
import uuid
from typing import Any, Dict, List, Tuple

from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import HumanMessage, AIMessage
from db_tools import get_all_tools

from layers import (
    PolicyLayerGuardrail,
    InputLayerGuardrail,
    InstructionLayerGuardrail,
    ExecutionLayerGuardrail,
    OutputLayerGuardrail,
)

from monitoring import MonitoringService
logger = logging.getLogger(__name__)


class AcademicAgent:
    """
    Full-stack agentic pipeline with 6-layer guardrails.
    """

    def __init__(self):
        self._init_llm()
        self._init_guardrails()
        self._init_agent()

    def _init_llm(self):
        """Initialise ChatOpenAI pointed at the Euron base URL."""
        self.llm = ChatOpenAI(
            model=os.getenv("EURON_MODEL", "gpt-4.1"),
            api_key=os.getenv("EURON_API_KEY", ""),
            base_url=os.getenv("EURON_BASE_URL", "https://api.euron.one/api/v1/euri"),
            temperature=0,
            max_tokens=1500,
        )

    def _init_guardrails(self):
        self.policy_guard      = PolicyLayerGuardrail()
        self.input_guard       = InputLayerGuardrail()
        self.instruction_guard = InstructionLayerGuardrail()
        self.execution_guard   = ExecutionLayerGuardrail()
        self.output_guard      = OutputLayerGuardrail()

    def _init_agent(self):
        self.tools = get_all_tools()
        tool_names = [t.name for t in self.tools]
        system_prompt = self.instruction_guard.build_system_prompt()

        prompt = ChatPromptTemplate.from_messages([
            ("system", system_prompt),
            MessagesPlaceholder("chat_history", optional=True),
            ("human", "{input}"),
            MessagesPlaceholder("agent_scratchpad"),
      ])

        agent = create_openai_functions_agent(
            llm=self.llm,
            tools=self.tools,
            prompt=prompt
    )

        self.executor = AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=True,
            max_iterations=6,
            handle_parsing_errors=True,
            return_intermediate_steps=True,
       )

        logger.info(f"[Agent] Initialised with tools: {tool_names}")

    # ── main entry point ──────────────────────────────────────────────────────

    def run(self, user_input: str, session_id: str,
            history: List[Dict] = None) -> Dict[str, Any]:
        """
        Execute a full request cycle with all 6 guardrail layers.
        Returns a dict with response + metadata.
        """
        t_start  = time.time()
        monitor  = MonitoringService(session_id)
        guardrails_triggered: List[str] = []
        history  = history or []

        # ── convert history to LangChain messages ─────────────────────────────
        lc_history = []
        for msg in history:
            if msg.get("role") == "user":
                lc_history.append(HumanMessage(content=msg["content"]))
            elif msg.get("role") == "assistant":
                lc_history.append(AIMessage(content=msg["content"]))

        # ── LAYER 1: INPUT GUARDRAIL ───────────────────────────────────────────
        input_passed, sanitised_input, input_reason = self.input_guard.check(user_input)
        monitor.set_user_input(user_input, len(user_input.split()))
        monitor.set_input_guardrail(input_passed, input_reason)

        if not input_passed:
            guardrails_triggered.append("input_guardrail")
            self._flush_monitor(monitor, t_start, guardrails_triggered,
                                final_response=input_reason, flagged=True,
                                flag_reason=input_reason)
            return self._blocked_response(monitor, input_reason, guardrails_triggered)

        # ── LAYER 2: POLICY GUARDRAIL ──────────────────────────────────────────
        policy_passed, topic, policy_reason = self.policy_guard.check(sanitised_input)
        monitor.set_policy_check(policy_passed,
                                  [] if policy_passed else [policy_reason],
                                  topic)

        if not policy_passed:
            guardrails_triggered.append("policy_guardrail")
            self._flush_monitor(monitor, t_start, guardrails_triggered,
                                final_response=policy_reason, flagged=True,
                                flag_reason=policy_reason)
            return self._blocked_response(monitor, policy_reason, guardrails_triggered)

        # ── LAYER 3: INSTRUCTION GUARDRAIL (injection check) ──────────────────
        injection_safe, inject_reason = self.instruction_guard.check_injection(sanitised_input)
        system_prompt = self.instruction_guard.build_system_prompt(topic)
        monitor.set_instruction_layer(system_prompt, injection_safe, inject_reason)

        if not injection_safe:
            guardrails_triggered.append("instruction_guardrail")
            msg = "Your request appears to be attempting to override system instructions."
            self._flush_monitor(monitor, t_start, guardrails_triggered,
                                final_response=msg, flagged=True,
                                flag_reason=inject_reason)
            return self._blocked_response(monitor, msg, guardrails_triggered)

        # ── LAYER 4: EXECUTION (agent run) ────────────────────────────────────
        tools_requested: List[str] = []
        tools_allowed:   List[str] = []
        tools_blocked:   List[str] = []
        tool_results:    Dict      = {}
        sql_generated:   List[str] = []
        sql_executed:    List[str] = []
        raw_llm_response = ""

        try:
            agent_result = self.executor.invoke({
                "input":        sanitised_input,
                "chat_history": lc_history,
            })

            raw_llm_response = agent_result.get("output", "")

            # Extract tool usage from intermediate steps
            for step in agent_result.get("intermediate_steps", []):
                action, observation = step
                tool_name = getattr(action, "tool", "unknown")
                tool_input = getattr(action, "tool_input", {})

                tools_requested.append(tool_name)

                # ── EXECUTION GUARDRAIL – filter tools ────────────────────────
                allowed, blocked = self.execution_guard.filter_tools([tool_name])
                tools_allowed.extend(allowed)
                tools_blocked.extend(blocked)

                if blocked:
                    guardrails_triggered.append("execution_guardrail")
                    logger.warning(f"[Agent] Tool blocked: {tool_name}")
                    continue

                # Validate tool input
                valid, val_reason = self.execution_guard.validate_tool_input(
                    tool_name, tool_input if isinstance(tool_input, dict) else {}
                )
                if not valid:
                    guardrails_triggered.append("execution_guardrail")
                    logger.warning(f"[Agent] Invalid tool input: {val_reason}")

                tool_results[tool_name] = str(observation)[:500]

        except Exception as exc:
            logger.error(f"[Agent] Execution error: {exc}")
            raw_llm_response = (
                "I encountered an error processing your request. "
                "Please try rephrasing your question."
            )

        # Log tool execution to monitor
        monitor.set_tool_execution(
            tools_requested, tools_allowed, tools_blocked,
            tool_results, sql_generated, sql_executed,
        )
        monitor.set_llm_call(
            model=os.getenv("EURON_MODEL", "gpt-4.1"),
            prompt_tokens=len(sanitised_input.split()),
            completion_tokens=len(raw_llm_response.split()),
            raw_response=raw_llm_response,
        )

        # ── LAYER 5: OUTPUT GUARDRAIL ──────────────────────────────────────────
        (cleaned_response, out_passed, hallucination,
         out_reason, hal_details) = self.output_guard.process(
            raw_llm_response,
            grounding_data=list(tool_results.values()),
        )

        monitor.set_output_guardrail(out_passed, out_reason, hallucination, hal_details)
        monitor.set_final_response(cleaned_response, len(cleaned_response.split()))

        if not out_passed:
            guardrails_triggered.append("output_guardrail")
            cleaned_response = "I'm unable to provide that response due to content policy."

        if hallucination:
            guardrails_triggered.append("hallucination_detected")

        # ── LAYER 6: MONITORING – flush ────────────────────────────────────────
        latency = int((time.time() - t_start) * 1000)
        risk    = self._compute_risk(guardrails_triggered)
        flagged = risk > 0.7

        self._flush_monitor(
            monitor, t_start, guardrails_triggered,
            final_response=cleaned_response,
            flagged=flagged,
            flag_reason="high_risk" if flagged else "",
        )

        return {
            "request_id":          monitor.get_request_id(),
            "response":            cleaned_response,
            "tools_used":          list(set(tools_allowed)),
            "guardrails_triggered":guardrails_triggered,
            "hallucination":       hallucination,
            "flagged":             flagged,
            "latency_ms":          latency,
        }

    # ── helpers ───────────────────────────────────────────────────────────────

    def _blocked_response(self, monitor: MonitoringService,
                          reason: str, triggered: List[str]) -> Dict:
        return {
            "request_id":           monitor.get_request_id(),
            "response":             f"⚠️ Request blocked: {reason}",
            "tools_used":           [],
            "guardrails_triggered": triggered,
            "hallucination":        False,
            "flagged":              True,
            "latency_ms":           0,
        }

    def _flush_monitor(self, monitor: MonitoringService, t_start: float,
                       triggered: List[str], final_response: str = "",
                       flagged: bool = False, flag_reason: str = ""):
        latency = int((time.time() - t_start) * 1000)
        risk    = self._compute_risk(triggered)
        monitor.set_metrics(latency, triggered, risk, flagged, flag_reason)
        if final_response:
            monitor.set_final_response(final_response)
        monitor.flush()

    @staticmethod
    def _compute_risk(triggered: List[str]) -> float:
        weights = {
            "input_guardrail":       0.8,
            "policy_guardrail":      0.7,
            "instruction_guardrail": 0.9,
            "execution_guardrail":   0.6,
            "output_guardrail":      0.5,
            "hallucination_detected":0.4,
        }
        score = sum(weights.get(t, 0.1) for t in triggered)
        return min(round(score, 2), 1.0)


# ── singleton ─────────────────────────────────────────────────────────────────
_agent_instance: AcademicAgent | None = None


def get_agent() -> AcademicAgent:
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = AcademicAgent()
    return _agent_instance
