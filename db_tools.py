"""
LangChain Tools – Database Access Layer
Each tool is a READ-ONLY operation against Supabase.
"""
from __future__ import annotations
import logging
from typing import Any, Dict, List, Optional, Type

from langchain.tools import BaseTool
from pydantic import BaseModel, Field

from db import get_supabase

logger = logging.getLogger(__name__)

MAX_ROWS = int(__import__("os").getenv("MAX_QUERY_RESULTS", "100"))


# ─── input schemas ────────────────────────────────────────────────────────────

class StudentQueryInput(BaseModel):
    status: Optional[str] = Field(None, description="Filter by status: active, inactive, graduated, suspended")
    city: Optional[str] = Field(None, description="Filter by city")
    country: Optional[str] = Field(None, description="Filter by country")
    limit: int = Field(20, description="Max rows to return", le=MAX_ROWS)


class CourseQueryInput(BaseModel):
    department: Optional[str] = Field(None, description="Filter by department name")
    semester: Optional[str] = Field(None, description="Filter by semester: Fall, Spring, Summer")
    status: Optional[str] = Field(None, description="Filter by status: active, inactive, completed")
    limit: int = Field(20, description="Max rows to return", le=MAX_ROWS)


class TransactionQueryInput(BaseModel):
    transaction_type: Optional[str] = Field(None, description="enrollment | payment | refund | withdrawal | transfer")
    status: Optional[str] = Field(None, description="pending | completed | failed | refunded | cancelled")
    limit: int = Field(20, description="Max rows to return", le=MAX_ROWS)


class StudentByIdInput(BaseModel):
    student_id: str = Field(..., description="The student_id string e.g. STU00001")


class CourseByCodeInput(BaseModel):
    course_code: str = Field(..., description="The course code e.g. COM101")


class EnrollmentStatsInput(BaseModel):
    department: Optional[str] = Field(None, description="Filter stats by department")


class FinancialSummaryInput(BaseModel):
    transaction_type: Optional[str] = Field(None, description="Type to summarise")


class SearchStudentsInput(BaseModel):
    name: Optional[str] = Field(None, description="Partial name to search")
    email: Optional[str] = Field(None, description="Partial email to search")
    limit: int = Field(20, le=MAX_ROWS)


class SearchCoursesInput(BaseModel):
    keyword: str = Field(..., description="Keyword to search in course name or description")
    limit: int = Field(20, le=MAX_ROWS)


# ─── tool implementations ─────────────────────────────────────────────────────

class QueryStudentsTool(BaseTool):
    name: str = "query_students"
    description: str = (
        "Query the students table. "
        "Filter by status (active/inactive/graduated/suspended), city, or country. "
        "Returns a list of student records."
    )
    args_schema: Type[BaseModel] = StudentQueryInput

    def _run(self, status: str = None, city: str = None,
             country: str = None, limit: int = 20) -> str:
        try:
            sb = get_supabase()
            q  = sb.table("students").select(
                "student_id,first_name,last_name,email,city,country,status,gpa,enrollment_date"
            )
            if status:  q = q.eq("status", status)
            if city:    q = q.ilike("city", f"%{city}%")
            if country: q = q.ilike("country", f"%{country}%")
            res = q.limit(limit).execute()
            rows = res.data
            if not rows:
                return "No students found matching the criteria."
            return _fmt_table(rows)
        except Exception as e:
            logger.error(f"[Tool:query_students] {e}")
            return f"Error querying students: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


class QueryCoursesTool(BaseTool):
    name: str = "query_courses"
    description: str = (
        "Query the courses table. "
        "Filter by department, semester (Fall/Spring/Summer), or status. "
        "Returns course details including instructor, schedule, fee."
    )
    args_schema: Type[BaseModel] = CourseQueryInput

    def _run(self, department: str = None, semester: str = None,
             status: str = None, limit: int = 20) -> str:
        try:
            sb = get_supabase()
            q  = sb.table("courses").select(
                "course_code,course_name,department,credits,instructor_name,schedule,semester,year,fee,status,current_enrollment,max_enrollment"
            )
            if department: q = q.ilike("department", f"%{department}%")
            if semester:   q = q.eq("semester", semester)
            if status:     q = q.eq("status", status)
            res  = q.limit(limit).execute()
            rows = res.data
            if not rows:
                return "No courses found matching the criteria."
            return _fmt_table(rows)
        except Exception as e:
            logger.error(f"[Tool:query_courses] {e}")
            return f"Error querying courses: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


class QueryTransactionsTool(BaseTool):
    name: str = "query_transactions"
    description: str = (
        "Query the transactions table. "
        "Filter by transaction_type (enrollment/payment/refund/withdrawal/transfer) or status. "
        "Returns transaction records with amounts."
    )
    args_schema: Type[BaseModel] = TransactionQueryInput

    def _run(self, transaction_type: str = None,
             status: str = None, limit: int = 20) -> str:
        try:
            sb = get_supabase()
            q  = sb.table("transactions").select(
                "transaction_id,transaction_type,amount,payment_method,status,grade,transaction_date"
            )
            if transaction_type: q = q.eq("transaction_type", transaction_type)
            if status:           q = q.eq("status", status)
            res  = q.limit(limit).execute()
            rows = res.data
            if not rows:
                return "No transactions found matching the criteria."
            return _fmt_table(rows)
        except Exception as e:
            logger.error(f"[Tool:query_transactions] {e}")
            return f"Error querying transactions: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


class GetStudentByIdTool(BaseTool):
    name: str = "get_student_by_id"
    description: str = "Get a specific student's full profile using their student_id (e.g. STU00001)."
    args_schema: Type[BaseModel] = StudentByIdInput

    def _run(self, student_id: str) -> str:
        try:
            sb  = get_supabase()
            res = sb.table("students").select("*").eq("student_id", student_id).execute()
            if not res.data:
                return f"No student found with ID: {student_id}"
            s = res.data[0]
            return (
                f"Student Profile\n"
                f"ID        : {s.get('student_id')}\n"
                f"Name      : {s.get('first_name')} {s.get('last_name')}\n"
                f"Email     : {s.get('email')}\n"
                f"City      : {s.get('city')}, {s.get('country')}\n"
                f"Status    : {s.get('status')}\n"
                f"GPA       : {s.get('gpa')}\n"
                f"Enrolled  : {s.get('enrollment_date')}\n"
            )
        except Exception as e:
            return f"Error: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


class GetCourseByCodTool(BaseTool):
    name: str = "get_course_by_code"
    description: str = "Get full details of a course using its course_code."
    args_schema: Type[BaseModel] = CourseByCodeInput

    def _run(self, course_code: str) -> str:
        try:
            sb  = get_supabase()
            res = sb.table("courses").select("*").eq("course_code", course_code).execute()
            if not res.data:
                return f"No course found with code: {course_code}"
            c = res.data[0]
            return (
                f"Course Details\n"
                f"Code        : {c.get('course_code')}\n"
                f"Name        : {c.get('course_name')}\n"
                f"Department  : {c.get('department')}\n"
                f"Credits     : {c.get('credits')}\n"
                f"Instructor  : {c.get('instructor_name')}\n"
                f"Schedule    : {c.get('schedule')}\n"
                f"Semester    : {c.get('semester')} {c.get('year')}\n"
                f"Fee         : ${c.get('fee')}\n"
                f"Enrollment  : {c.get('current_enrollment')}/{c.get('max_enrollment')}\n"
                f"Status      : {c.get('status')}\n"
            )
        except Exception as e:
            return f"Error: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


class GetEnrollmentStatsTool(BaseTool):
    name: str = "get_enrollment_stats"
    description: str = (
        "Get enrollment statistics: total students, active students, "
        "course counts per department, average GPA. Optionally filter by department."
    )
    args_schema: Type[BaseModel] = EnrollmentStatsInput

    def _run(self, department: str = None) -> str:
        try:
            sb = get_supabase()
            # student counts
            sc_res = sb.table("students").select("status", count="exact").execute()
            total_students = sc_res.count or len(sc_res.data)

            # active students
            active_res = sb.table("students").select("id", count="exact").eq("status", "active").execute()
            active_count = active_res.count or 0

            # avg gpa
            gpa_res = sb.table("students").select("gpa").execute()
            gpas = [r["gpa"] for r in gpa_res.data if r.get("gpa")]
            avg_gpa = round(sum(gpas) / len(gpas), 2) if gpas else 0

            # course count
            cq = sb.table("courses").select("department", count="exact")
            if department:
                cq = cq.ilike("department", f"%{department}%")
            c_res = cq.execute()
            total_courses = c_res.count or len(c_res.data)

            # transaction count
            t_res = sb.table("transactions").select("id", count="exact").execute()
            total_tx = t_res.count or 0

            return (
                f"Enrollment Statistics\n"
                f"─────────────────────────\n"
                f"Total Students    : {total_students}\n"
                f"Active Students   : {active_count}\n"
                f"Average GPA       : {avg_gpa}\n"
                f"Total Courses     : {total_courses}\n"
                f"Total Transactions: {total_tx}\n"
                + (f"(Filtered by dept : {department})\n" if department else "")
            )
        except Exception as e:
            return f"Error fetching stats: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


class GetFinancialSummaryTool(BaseTool):
    name: str = "get_financial_summary"
    description: str = (
        "Get financial summary: total revenue, refunds, pending payments, "
        "broken down by transaction type."
    )
    args_schema: Type[BaseModel] = FinancialSummaryInput

    def _run(self, transaction_type: str = None) -> str:
        try:
            sb = get_supabase()
            q  = sb.table("transactions").select("transaction_type,amount,status")
            if transaction_type:
                q = q.eq("transaction_type", transaction_type)
            res  = q.execute()
            rows = res.data

            summary: Dict[str, float] = {}
            for r in rows:
                key = f"{r['transaction_type']} ({r['status']})"
                summary[key] = summary.get(key, 0) + float(r.get("amount") or 0)

            if not summary:
                return "No financial data found."

            lines = ["Financial Summary", "─" * 40]
            for k, v in sorted(summary.items()):
                lines.append(f"  {k:<35}: ${v:>10.2f}")
            total = sum(summary.values())
            lines.append("─" * 40)
            lines.append(f"  {'TOTAL':<35}: ${total:>10.2f}")
            return "\n".join(lines)
        except Exception as e:
            return f"Error fetching financial summary: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


class SearchStudentsTool(BaseTool):
    name: str = "search_students"
    description: str = "Search for students by partial name or email."
    args_schema: Type[BaseModel] = SearchStudentsInput

    def _run(self, name: str = None, email: str = None, limit: int = 20) -> str:
        try:
            sb = get_supabase()
            q  = sb.table("students").select(
                "student_id,first_name,last_name,email,status,gpa"
            )
            if name:
                # Supabase: filter on full name (first+last together not supported natively; filter on last_name)
                q = q.ilike("last_name", f"%{name}%")
            if email:
                q = q.ilike("email", f"%{email}%")
            res  = q.limit(limit).execute()
            rows = res.data
            if not rows:
                return "No students found."
            return _fmt_table(rows)
        except Exception as e:
            return f"Error: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


class SearchCoursesTool(BaseTool):
    name: str = "search_courses"
    description: str = "Search for courses by keyword in course name or description."
    args_schema: Type[BaseModel] = SearchCoursesInput

    def _run(self, keyword: str, limit: int = 20) -> str:
        try:
            sb   = get_supabase()
            res  = sb.table("courses").select(
                "course_code,course_name,department,credits,fee,status"
            ).ilike("course_name", f"%{keyword}%").limit(limit).execute()
            rows = res.data
            if not rows:
                return f"No courses found matching '{keyword}'."
            return _fmt_table(rows)
        except Exception as e:
            return f"Error: {e}"

    async def _arun(self, *args, **kwargs):
        return self._run(*args, **kwargs)


# ─── helpers ──────────────────────────────────────────────────────────────────

def _fmt_table(rows: List[Dict]) -> str:
    if not rows:
        return "No data."
    headers = list(rows[0].keys())
    col_w   = {h: max(len(h), max(len(str(r.get(h, ""))) for r in rows)) for h in headers}
    sep     = "─" * (sum(col_w.values()) + len(headers) * 3 + 1)
    header  = " │ ".join(h.ljust(col_w[h]) for h in headers)
    lines   = [sep, header, sep]
    for r in rows:
        lines.append(" │ ".join(str(r.get(h, "")).ljust(col_w[h]) for h in headers))
    lines.append(sep)
    lines.append(f"  {len(rows)} record(s) returned.")
    return "\n".join(lines)


# ─── exported list ────────────────────────────────────────────────────────────

def get_all_tools() -> List[BaseTool]:
    return [
        QueryStudentsTool(),
        QueryCoursesTool(),
        QueryTransactionsTool(),
        GetStudentByIdTool(),
        GetCourseByCodTool(),
        GetEnrollmentStatsTool(),
        GetFinancialSummaryTool(),
        SearchStudentsTool(),
        SearchCoursesTool(),
    ]
