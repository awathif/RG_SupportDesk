
from . import db
from . import gmail_tool
from . import verify
from . import tools


def create_request(
    order_id: str,
    customer_name: str,
    customer_email: str,
    request_type: str,
    description: str,
    refund_amount: float | None = None
) -> int:
    """Create a support request and apply escalation rules."""

    order_id = (order_id or "").strip().upper()
    customer_name = (customer_name or "").strip()
    customer_email = (customer_email or "").strip().lower()
    description = (description or "").strip()

    allowed_types = {
        "refund",
        "replacement",
        "damaged_item",
        "warranty",
        "shipping",
        "other",
        "legal"
    }

    if not order_id or not customer_name or not customer_email:
        raise ValueError("Customer and order details are required.")

    order = verify.find_order(order_id, customer_email)
    if not order:
        raise ValueError("The order number and customer email do not match.")
    customer_name = order["customer_name"]

    if request_type not in allowed_types:
        raise ValueError("Invalid request type.")

    if not description:
        raise ValueError("Please provide a description.")

    if len(description) > 5000:
        raise ValueError("Description is too long.")

    if request_type == "refund":
        if refund_amount is None or refund_amount <= 0:
            raise ValueError("Enter a valid refund amount.")

    elif refund_amount is not None:
        raise ValueError("Refund amount is only valid for refund requests.")

    # Legal threats and chargebacks must go to a team lead.
    is_legal = (
        request_type == "legal"
        or any(word in description.lower() for word in tools.LEGAL_WORDS)
    )

    # Refunds above RM100 require manager approval.
    if is_legal:
        status = "team_lead_review"

    elif request_type == "refund" and refund_amount > 100:
        status = "manager_review"

    else:
        status = "pending"

    with db.connect() as conn:
        row = conn.execute(
            """
            INSERT INTO support_requests (
                order_id,
                customer_name,
                customer_email,
                request_type,
                description,
                refund_amount,
                status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING request_id
            """,
            (
                order_id,
                customer_name,
                customer_email,
                request_type,
                description,
                refund_amount,
                status
            )
        ).fetchone()

    return row["request_id"]


def get_requests(status=None):

    with db.connect() as conn:

        if status:
            rows = conn.execute(
                """
                SELECT *
                FROM support_requests
                WHERE status = %s
                ORDER BY created_at ASC
                """,
                (status,)
            ).fetchall()

        else:
            rows = conn.execute(
                """
                SELECT *
                FROM support_requests
                ORDER BY created_at DESC
                """
            ).fetchall()

    return [dict(row) for row in rows]


def update_status(request_id, new_status, staff_id):

    allowed = {
        "approved",
        "rejected",
        "in_progress",
        "completed"
    }

    if new_status not in allowed:
        raise ValueError("Invalid status.")

    with db.connect() as conn:
        staff_account = conn.execute("""SELECT role, is_active
            FROM customers WHERE customer_id = %s""",
            (staff_id,)
        ).fetchone()

        if (
            not staff_account
            or staff_account["role"] != "emp"
            or not staff_account["is_active"]
        ):
            raise ValueError("Staff authorization required.")

        request = conn.execute(
            """
            SELECT *
            FROM support_requests
            WHERE request_id = %s
            FOR UPDATE
            """,
            (request_id,)
        ).fetchone()

        if not request:
            raise ValueError("Support request not found.")

        current = request["status"]

        transitions = {
            "approved": {"pending"},
            "rejected": {"pending"},
            "in_progress": {"approved"},
            "completed": {"in_progress"}
        }

        if current not in transitions[new_status]:
            raise ValueError("This status change is not allowed.")

        if new_status == "approved":
            if request["request_type"] == "refund":
                if request["refund_amount"] > 100:
                    raise ValueError(
                        "Refunds above RM100 require manager approval."
                    )

        if new_status == "approved":
            if request["request_type"] == "legal":
                raise ValueError(
                    "Legal matters must be handled by a team lead."
                )

        conn.execute(
            """
            UPDATE support_requests
            SET status = %s,
                assigned_staff_id = %s,
                updated_at = now(),
                completed_at = CASE
                    WHEN %s = 'completed' THEN now()
                    ELSE completed_at
                END
            WHERE request_id = %s
            """,
            (
                new_status,
                staff_id,
                new_status,
                request_id
            )
        )


def get_dashboard_stats():

    with db.connect() as conn:

        row = conn.execute(
            """
            SELECT

                COUNT(*) FILTER (
                    WHERE status = 'completed'
                    AND completed_at >= now() - interval '7 days'
                ) AS completed_week,

                COUNT(*) FILTER (
                    WHERE status = 'completed'
                    AND completed_at >= date_trunc(
                        'day', now() AT TIME ZONE 'Asia/Kuala_Lumpur'
                    ) AT TIME ZONE 'Asia/Kuala_Lumpur'
                      - interval '1 day'
                    AND completed_at < date_trunc(
                        'day', now() AT TIME ZONE 'Asia/Kuala_Lumpur'
                    ) AT TIME ZONE 'Asia/Kuala_Lumpur'
                ) AS completed_yesterday,

                COUNT(*) FILTER (
                    WHERE status = 'completed'
                    AND completed_at >= date_trunc(
                        'day', now() AT TIME ZONE 'Asia/Kuala_Lumpur'
                    ) AT TIME ZONE 'Asia/Kuala_Lumpur'
                ) AS completed_today,

                COUNT(*) FILTER (
                    WHERE status IN (
                        'pending',
                        'approved',
                        'in_progress',
                        'manager_review',
                        'team_lead_review'
                    )
                    AND created_at >= date_trunc(
                        'day', now() AT TIME ZONE 'Asia/Kuala_Lumpur'
                    ) AT TIME ZONE 'Asia/Kuala_Lumpur'
                ) AS pending_today

            FROM support_requests
            """
        ).fetchone()

    return dict(row)


# ==========================================
# CASES FROM THE AI AGENT (customer chat)
# ==========================================
# They share the queue with the form requests. The agent's e-mail is kept in ai_draft, so a restart of the app loses
# nothing: a person approves it here and it is sent from here.

def _require_staff(conn, staff_id):
    staff = conn.execute("SELECT role, is_active FROM customers WHERE customer_id = %s", (staff_id,)).fetchone()
    if not staff or staff["role"] != "emp" or not staff["is_active"]:
        raise ValueError("Staff authorization required.")


def create_ai_case(order: dict, ticket: str, request_type: str, refund_amount: float | None, draft: str,
                   reasons: list[str], escalation: str | None, sent_reply: str | None = None) -> int:
    """Record a case the agent handled. sent_reply set = the agent already sent it (no person needed): completed.
    Otherwise it waits for staff: a legal case goes to the team lead, a refund above the limit to the manager."""
    if request_type not in {"refund", "replacement", "damaged_item", "warranty", "shipping", "other", "legal"}:
        request_type = "other"
    if sent_reply is not None:
        status = "completed"
    elif escalation == "team_lead":
        status = "team_lead_review"
    elif escalation == "manager":
        status = "manager_review"
    else:
        status = "pending"
    with db.connect() as conn:
        row = conn.execute(
            """INSERT INTO support_requests
                   (order_id, customer_name, customer_email, request_type, description, refund_amount, status,
                    source, ai_draft, risk_reasons, final_reply, completed_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, 'ai', %s, %s, %s,
                       CASE WHEN %s::text = 'completed' THEN now() END)
               RETURNING request_id""",
            (order["order_id"], order["customer_name"], order["customer_email"].lower(), request_type,
             (ticket or "")[:5000], refund_amount, status, draft, "; ".join(reasons) or None, sent_reply, status)
        ).fetchone()
    return row["request_id"]


def decide_ai_request(request_id: int, action: str, staff_id: str, text: str | None = None, note: str = "") -> None:
    """A person decides a waiting AI case. 'approve' sends the (possibly edited) reply and completes the case;
    'reject' sends nothing. If the e-mail cannot be sent, nothing changes and the case stays waiting."""
    if action not in ("approve", "reject"):
        raise ValueError("Invalid action.")
    with db.connect() as conn:
        _require_staff(conn, staff_id)
        case = conn.execute("SELECT * FROM support_requests WHERE request_id = %s FOR UPDATE",
                            (request_id,)).fetchone()
        if not case or case["source"] != "ai":
            raise ValueError("Support request not found.")
        if case["status"] != "pending":
            raise ValueError("This case is not waiting for staff approval.")
        if action == "approve":
            reply = (text or case["ai_draft"] or "").strip()
            if not reply:
                raise ValueError("The reply is empty.")
            try:
                gmail_tool.send_email(case["customer_email"], f"Your support request - order {case['order_id']}",
                                      reply)
            except gmail_tool.MailError as error:
                raise ValueError(f"NOT SENT: {error}") from None
            conn.execute("""UPDATE support_requests
                            SET status = 'completed', assigned_staff_id = %s, final_reply = %s, staff_note = %s,
                                updated_at = now(), completed_at = now()
                            WHERE request_id = %s""", (staff_id, reply, note or None, request_id))
        else:
            conn.execute("""UPDATE support_requests
                            SET status = 'rejected', assigned_staff_id = %s, staff_note = %s, updated_at = now()
                            WHERE request_id = %s""", (staff_id, note or None, request_id))
