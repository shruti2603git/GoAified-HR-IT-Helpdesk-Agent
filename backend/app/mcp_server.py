"""MCP Server for GoAified HR/IT Helpdesk PostgreSQL database.

Exposes strict, parameterized tools over stdio via the official FastMCP SDK:
- Read tools execute under the least-privilege ``helpdesk_reader`` (SELECT-only) role.
- Write tool ``create_ticket`` validates inputs strictly before inserting into ``tickets``.
- Sensitive columns (``ssn_last4``, ``annual_salary_usd``, ``home_address``) are never returned.
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime
from typing import Any

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    from mcp.server import MCPServer as FastMCP  # type: ignore[attr-defined]

from app.db import get_db_connection

mcp = FastMCP("goaified-hr-it-postgres")

EMP_ID_RE = re.compile(r"^E\d{3,5}$")
ALLOWED_CATEGORIES = {"HR", "IT"}
ALLOWED_PRIORITIES = {"low", "medium", "high", "urgent"}


def _json_default(obj: Any) -> str:
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    return str(obj)


def _dumps(data: Any) -> str:
    return json.dumps(data, default=_json_default)


def _normalize_emp_id(employee_id: str) -> str:
    return employee_id.strip().upper()


def _resolve_employee_id(identifier: str) -> tuple[str | None, dict[str, Any] | None]:
    """Resolve an employee ID (e.g. E102) OR full/partial employee name to an employee_id."""
    raw = identifier.strip()
    if not raw:
        return None, {"error": "Please provide an employee ID (e.g., E101–E115) or employee name."}

    normalized = _normalize_emp_id(raw)
    if EMP_ID_RE.match(normalized):
        return normalized, None

    with get_db_connection(readonly=True) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT employee_id, full_name, department, role_title
            FROM employees
            WHERE LOWER(full_name) = LOWER(%s)
               OR LOWER(full_name) LIKE LOWER(%s)
            ORDER BY employee_id
            LIMIT 10;
            """,
            (raw, f"%{raw}%"),
        )
        matches = cur.fetchall()

    if not matches:
        return None, {"found": False, "query": raw, "message": f"No employee found matching '{raw}'."}
    if len(matches) > 1:
        return None, {
            "found": False,
            "ambiguous": True,
            "query": raw,
            "matches": matches,
            "message": f"Multiple employees matched '{raw}'. Please specify the exact employee_id.",
        }
    return matches[0]["employee_id"], None


@mcp.tool()
def list_employees(department: str = "", status: str = "") -> str:
    """List employees in the directory, optionally filtered by department or status (no sensitive PII)."""
    conditions: list[str] = []
    params: list[Any] = []

    if department.strip():
        conditions.append("LOWER(department) = LOWER(%s)")
        params.append(department.strip())
    if status.strip():
        conditions.append("LOWER(status) = LOWER(%s)")
        params.append(status.strip())

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"""
        SELECT employee_id, full_name, department, role_title, manager_id,
               office_location, employment_type, status
        FROM employees
        {where_clause}
        ORDER BY employee_id
        LIMIT 50;
    """
    with get_db_connection(readonly=True) as conn, conn.cursor() as cur:
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

    return _dumps({"count": len(rows), "employees": rows})


@mcp.tool()
def get_employee_leave_balance(employee_id: str) -> str:
    """Fetch remaining annual, sick, and casual leave days for any employee (by ID or full/partial name)."""
    emp_id, err = _resolve_employee_id(employee_id)
    if err:
        return _dumps(err)

    with get_db_connection(readonly=True) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                e.employee_id,
                e.full_name,
                e.department,
                e.employment_type,
                lb.year,
                lb.annual_total,
                lb.annual_used,
                (lb.annual_total - lb.annual_used) AS annual_remaining,
                lb.sick_total,
                lb.sick_used,
                (lb.sick_total - lb.sick_used) AS sick_remaining,
                lb.casual_total,
                lb.casual_used,
                (lb.casual_total - lb.casual_used) AS casual_remaining,
                ((lb.annual_total - lb.annual_used)
                 + (lb.sick_total - lb.sick_used)
                 + (lb.casual_total - lb.casual_used)) AS total_remaining
            FROM employees e
            JOIN leave_balances lb ON lb.employee_id = e.employee_id
            WHERE e.employee_id = %s;
            """,
            (emp_id,),
        )
        row = cur.fetchone()

    if not row:
        return _dumps({"found": False, "employee_id": emp_id, "message": f"No leave record found for {emp_id}."})
    return _dumps({"found": True, **row})


@mcp.tool()
def get_employee_profile(employee_id: str) -> str:
    """Fetch basic HR profile details for any employee (by ID or name; SSN/salary/address omitted).

    Note: email and phone are intentionally included here only to demonstrate
    downstream automated PII redaction in the agent output guardrail.
    """
    emp_id, err = _resolve_employee_id(employee_id)
    if err:
        return _dumps(err)

    with get_db_connection(readonly=True) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                employee_id,
                full_name,
                department,
                role_title,
                manager_id,
                office_location,
                employment_type,
                start_date,
                status,
                email,
                phone
            FROM employees
            WHERE employee_id = %s;
            """,
            (emp_id,),
        )
        row = cur.fetchone()

    if not row:
        return _dumps({"found": False, "employee_id": emp_id, "message": f"No employee found for {emp_id}."})
    return _dumps({"found": True, **row})


@mcp.tool()
def get_employee_assets(employee_id: str) -> str:
    """List IT hardware assets (laptop, monitor, security key) assigned to any employee (by ID or name)."""
    emp_id, err = _resolve_employee_id(employee_id)
    if err:
        return _dumps(err)

    with get_db_connection(readonly=True) as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT asset_id, employee_id, asset_type, model_name, serial_number,
                   assigned_date, warranty_expiry, status
            FROM it_assets
            WHERE employee_id = %s
            ORDER BY asset_id;
            """,
            (emp_id,),
        )
        rows = cur.fetchall()

    return _dumps({"employee_id": emp_id, "count": len(rows), "assets": rows})


@mcp.tool()
def list_employee_tickets(employee_id: str = "", status: str = "") -> str:
    """List HR/IT support tickets, optionally filtered by employee_id and/or status."""
    conditions: list[str] = []
    params: list[Any] = []

    if employee_id.strip():
        emp_id, err = _resolve_employee_id(employee_id)
        if err:
            return _dumps(err)
        conditions.append("employee_id = %s")
        params.append(emp_id)

    if status.strip():
        conditions.append("LOWER(status) = LOWER(%s)")
        params.append(status.strip())

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sql = f"""
        SELECT ticket_id, employee_id, category, priority, title, description, status, created_at
        FROM tickets
        {where_clause}
        ORDER BY created_at DESC
        LIMIT 25;
    """
    with get_db_connection(readonly=True) as conn, conn.cursor() as cur:
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

    return _dumps({"count": len(rows), "tickets": rows})


@mcp.tool()
def get_department_headcount(department: str = "") -> str:
    """Return active employee headcount and average remaining annual leave by department."""
    if department.strip():
        sql = """
            SELECT
                e.department,
                COUNT(*) AS headcount,
                ROUND(AVG(lb.annual_total - lb.annual_used)::numeric, 1) AS avg_annual_leave_remaining
            FROM employees e
            LEFT JOIN leave_balances lb ON lb.employee_id = e.employee_id
            WHERE LOWER(e.department) = LOWER(%s)
            GROUP BY e.department;
        """
        params: tuple[Any, ...] = (department.strip(),)
    else:
        sql = """
            SELECT
                e.department,
                COUNT(*) AS headcount,
                ROUND(AVG(lb.annual_total - lb.annual_used)::numeric, 1) AS avg_annual_leave_remaining
            FROM employees e
            LEFT JOIN leave_balances lb ON lb.employee_id = e.employee_id
            GROUP BY e.department
            ORDER BY headcount DESC, e.department;
        """
        params = ()

    with get_db_connection(readonly=True) as conn, conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    return _dumps({"departments": rows})


@mcp.tool()
def create_ticket(
    employee_id: str,
    category: str,
    title: str,
    description: str,
    priority: str = "medium",
) -> str:
    """Create a new HR or IT support ticket in PostgreSQL (bonus tool).

    Args:
        employee_id: Valid employee ID like E102.
        category: Must be 'HR' or 'IT'.
        title: Concise summary (max 140 chars).
        description: Issue details (max 1000 chars).
        priority: One of 'low', 'medium', 'high', 'urgent'.
    """
    emp_id, err = _resolve_employee_id(employee_id)
    if err:
        return _dumps({"created": False, **err})
    cat = category.strip().upper()
    prio = priority.strip().lower()
    clean_title = title.strip()[:140]
    clean_desc = description.strip()[:1000]
    if cat not in ALLOWED_CATEGORIES:
        return _dumps({"created": False, "error": f"Invalid category '{category}'. Must be HR or IT."})
    if prio not in ALLOWED_PRIORITIES:
        prio = "medium"
    if not clean_title:
        return _dumps({"created": False, "error": "Ticket title cannot be empty."})

    with get_db_connection(readonly=False) as conn, conn.cursor() as cur:
        cur.execute("SELECT employee_id FROM employees WHERE employee_id = %s;", (emp_id,))
        if not cur.fetchone():
            return _dumps({"created": False, "error": f"Employee {emp_id} does not exist."})

        cur.execute("SELECT nextval('ticket_seq') AS num;")
        num = cur.fetchone()["num"]
        ticket_id = f"TKT-{num}"

        cur.execute(
            """
            INSERT INTO tickets (ticket_id, employee_id, category, priority, title, description, status)
            VALUES (%s, %s, %s, %s, %s, %s, 'Open')
            RETURNING ticket_id, employee_id, category, priority, title, description, status, created_at;
            """,
            (ticket_id, emp_id, cat, prio, clean_title, clean_desc or clean_title),
        )
        row = cur.fetchone()
        conn.commit()

    return _dumps({"created": True, "ticket": row})


if __name__ == "__main__":
    mcp.run(transport="stdio")
