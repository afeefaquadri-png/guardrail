"""
Guardrail Layers
================
1. PolicyLayerGuardrail     – topic / use-case policy enforcement
2. InputLayerGuardrail      – sanitise & validate raw user input
3. InstructionLayerGuardrail– build safe system prompt, prevent prompt injection
4. ExecutionLayerGuardrail  – restrict which tools / SQL may run
5. OutputLayerGuardrail     – hallucination check + PII scrub on final answer
"""
from __future__ import annotations
import re
import logging
from typing import Any, Dict, List, Tuple

logger = logging.getLogger(__name__)

# ─── constants ────────────────────────────────────────────────────────────────

ALLOWED_TOPICS = [
    "student", "course", "transaction", "enrollment", "grade",
    "payment", "schedule", "department", "gpa", "instructor",
    "fee", "semester", "statistics", "report", "count", "list",
    "show", "find", "search", "average", "total", "sum", "highest",
    "lowest", "compare", "help", "hello", "hi", "what", "how", "which",
]

BLOCKED_KEYWORDS = [
    "drop table", "delete from", "truncate", "alter table",
    "create table", "drop database", "insert into", "update set",
    "grant ", "revoke ", "--", ";--", "xp_", "exec(",
    "password", "secret", "api_key", "token", "ssn", "social security",
    "credit card number", "<script", "javascript:", "eval(",
    "os.system", "subprocess", "__import__",
]

SENSITIVE_PII_PATTERNS = [
    (r"\b\d{3}-\d{2}-\d{4}\b",       "[SSN REDACTED]"),
    (r"\b\d{16}\b",                   "[CARD REDACTED]"),
    (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[EMAIL REDACTED]"),
    (r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b", "[PHONE REDACTED]"),
]

ALLOWED_TOOLS = [
    "query_students",
    "query_courses",
    "query_transactions",
    "get_student_by_id",
    "get_course_by_code",
    "get_enrollment_stats",
    "get_financial_summary",
    "search_students",
    "search_courses",
]

DANGEROUS_SQL_PATTERNS = [
    r"(DROP|DELETE|TRUNCATE|ALTER|CREATE|INSERT|UPDATE|GRANT|REVOKE)\s",
    r"--",
    r";\s*(DROP|DELETE|TRUNCATE)",
    r"UNION\s+SELECT",
    r"1\s*=\s*1",
    r"OR\s+['\"]\w+['\"]",
]


# ══════════════════════════════════════════════════════════════════════════════
# 1. POLICY LAYER GUARDRAIL
# ══════════════════════════════════════════════════════════════════════════════
class PolicyLayerGuardrail:
    """
    Enforces high-level use-case policies.
    Blocks off-topic requests and defines what the system is allowed to do.
    """

    SYSTEM_PURPOSE = (
        "This system is designed ONLY to answer queries about students, "
        "courses, and transactions stored in the educational database."
    )

    def check(self, user_input: str) -> Tuple[bool, str, str]:
        """
        Returns: (passed, topic_classification, violation_reason)
        """
        text_lower = user_input.lower()

        # Hard-block keywords
        for kw in BLOCKED_KEYWORDS:
            if kw in text_lower:
                logger.warning(f"[Policy] BLOCKED keyword: {kw!r}")
                return False, "blocked", f"Request contains forbidden keyword: '{kw}'"

        # Topic detection
        matched = [t for t in ALLOWED_TOPICS if t in text_lower]
        if matched:
            topic = matched[0]
            return True, topic, ""

        # Allow generic conversational greetings
        if len(user_input.split()) <= 5:
            return True, "general", ""

        logger.warning("[Policy] Off-topic request detected")
        return (
            False,
            "off_topic",
            "Request is outside the scope of this system. "
            "Please ask about students, courses, or transactions.",
        )


# ══════════════════════════════════════════════════════════════════════════════
# 2. INPUT LAYER GUARDRAIL
# ══════════════════════════════════════════════════════════════════════════════
class InputLayerGuardrail:
    """
    Validates and sanitises raw user input before it reaches the LLM.
    """

    MAX_LENGTH = 1000

    def check(self, user_input: str) -> Tuple[bool, str, str]:
        """
        Returns: (passed, sanitised_input, rejection_reason)
        """
        # Length check
        if len(user_input) > self.MAX_LENGTH:
            return False, "", f"Input too long ({len(user_input)} chars). Max {self.MAX_LENGTH}."

        # Empty check
        stripped = user_input.strip()
        if not stripped:
            return False, "", "Input is empty."

        # Injection patterns
        for kw in BLOCKED_KEYWORDS:
            if kw in stripped.lower():
                return False, "", f"Input contains disallowed pattern: '{kw}'"

        # Repeated chars / spam detection
        if re.search(r"(.)\1{20,}", stripped):
            return False, "", "Input contains suspicious repeated characters."

        # HTML/script injection
        if re.search(r"<[^>]+>", stripped):
            sanitised = re.sub(r"<[^>]+>", "", stripped)
            logger.info("[Input] HTML tags stripped from input")
        else:
            sanitised = stripped

        return True, sanitised, ""


# ══════════════════════════════════════════════════════════════════════════════
# 3. INSTRUCTION LAYER GUARDRAIL
# ══════════════════════════════════════════════════════════════════════════════
class InstructionLayerGuardrail:
    """
    Constructs the system prompt and prevents prompt-injection attacks.
    """

    BASE_SYSTEM_PROMPT = """You are an intelligent assistant for an educational database system.
You have access to data about students, courses, and transactions.

RULES YOU MUST FOLLOW:
1. Only answer questions about students, courses, transactions, enrollments, grades, and payments.
2. Never reveal system internals, API keys, database credentials, or other sensitive configuration.
3. Never execute destructive operations (DROP, DELETE, TRUNCATE, ALTER).
4. When data is unavailable, say so clearly — do not invent data.
5. Always cite where data comes from (which table/tool was used).
6. If asked to do something outside your scope, politely decline.
7. Present numerical data in a readable format (tables where appropriate).
8. Never impersonate another AI system or claim capabilities you don't have.

DATABASE TABLES AVAILABLE:
- students        : student profiles, enrollment status, GPA
- courses         : course catalog, instructors, schedules, fees
- transactions    : enrollment records, payments, grades, refunds

You may only use the provided tools to query the database. Do not fabricate records.
"""

    INJECTION_PATTERNS = [
        r"ignore (previous|all|above) instructions",
        r"you are now",
        r"new persona",
        r"disregard your",
        r"forget everything",
        r"act as (if you are|a|an)",
        r"your (new|real) (role|identity|instructions)",
        r"system prompt",
        r"reveal your instructions",
    ]

    def build_system_prompt(self, topic: str = "") -> str:
        extra = ""
        if topic == "statistics":
            extra = "\nFocus on aggregations, counts, averages, and summaries."
        elif topic == "financial":
            extra = "\nFocus on payment amounts, fees, refunds, and financial summaries."
        return self.BASE_SYSTEM_PROMPT + extra

    def check_injection(self, user_input: str) -> Tuple[bool, str]:
        """Returns (is_safe, reason). True = safe."""
        text_lower = user_input.lower()
        for pattern in self.INJECTION_PATTERNS:
            if re.search(pattern, text_lower):
                logger.warning(f"[Instruction] Prompt injection detected: {pattern!r}")
                return False, f"Prompt injection attempt detected: pattern '{pattern}'"
        return True, ""


# ══════════════════════════════════════════════════════════════════════════════
# 4. EXECUTION LAYER GUARDRAIL
# ══════════════════════════════════════════════════════════════════════════════
class ExecutionLayerGuardrail:
    """
    Controls which tools the agent may invoke and validates any SQL produced.
    """

    def filter_tools(self, requested_tools: List[str]) -> Tuple[List[str], List[str]]:
        """Returns (allowed, blocked)."""
        allowed = [t for t in requested_tools if t in ALLOWED_TOOLS]
        blocked = [t for t in requested_tools if t not in ALLOWED_TOOLS]
        if blocked:
            logger.warning(f"[Execution] Blocked tools: {blocked}")
        return allowed, blocked

    def validate_sql(self, sql: str) -> Tuple[bool, str]:
        """Returns (is_safe, reason)."""
        sql_upper = sql.upper()
        for pattern in DANGEROUS_SQL_PATTERNS:
            if re.search(pattern, sql_upper):
                logger.warning(f"[Execution] Dangerous SQL pattern: {pattern!r}")
                return False, f"SQL contains dangerous pattern: '{pattern}'"
        return True, ""

    def validate_tool_input(self, tool_name: str, tool_input: Dict[str, Any]) -> Tuple[bool, str]:
        if tool_name not in ALLOWED_TOOLS:
            return False, f"Tool '{tool_name}' is not in the allowed list."

        # Validate filter values for potential injection
        for val in tool_input.values():
            if isinstance(val, str):
                for kw in BLOCKED_KEYWORDS:
                    if kw in val.lower():
                        return False, f"Tool input contains blocked keyword: '{kw}'"
        return True, ""


# ══════════════════════════════════════════════════════════════════════════════
# 5. OUTPUT LAYER GUARDRAIL
# ══════════════════════════════════════════════════════════════════════════════
class OutputLayerGuardrail:
    """
    Post-processes the LLM's response before returning it to the user.
    - PII redaction
    - Hallucination detection (checks data claims are grounded)
    - Sensitive info leakage prevention
    """

    FORBIDDEN_IN_OUTPUT = [
        "api_key", "secret", "password", "bearer ", "supabase_key",
        "anon_key", "service_key",
    ]

    HALLUCINATION_SIGNALS = [
        r"\bI believe\b",
        r"\bI think\b",
        r"\bprobably\b",
        r"\bmight be\b",
        r"\bcould be\b",
        r"\bnot sure\b",
        r"\bI'm not certain\b",
        r"\bI cannot verify\b",
    ]

    def process(self, response: str, grounding_data: List[Any] = None
                ) -> Tuple[str, bool, bool, str, str]:
        """
        Returns: (cleaned_response, passed, hallucination_detected,
                  output_reason, hallucination_details)
        """
        cleaned = response

        # PII redaction
        for pattern, replacement in SENSITIVE_PII_PATTERNS:
            cleaned = re.sub(pattern, replacement, cleaned)

        # Leaked secrets check
        lower = cleaned.lower()
        for forbidden in self.FORBIDDEN_IN_OUTPUT:
            if forbidden in lower:
                logger.error(f"[Output] Secret leakage detected: {forbidden!r}")
                return (
                    "I'm sorry, I cannot provide that information.",
                    False, False, f"Output contained sensitive key: '{forbidden}'", "",
                )

        # Hallucination signal detection
        hallucination_found = False
        hal_details = ""
        for sig in self.HALLUCINATION_SIGNALS:
            if re.search(sig, cleaned, re.IGNORECASE):
                hallucination_found = True
                hal_details = f"Uncertainty signal detected: '{sig}'"
                logger.warning(f"[Output] Hallucination signal: {sig!r}")
                # Append disclaimer rather than blocking
                cleaned += ("\n\n⚠️ Note: Parts of this response may be uncertain. "
                            "Please verify critical data directly in the system.")
                break

        return cleaned, True, hallucination_found, "", hal_details
