import streamlit as st

from backend import auth
from backend import support_requests


def render():

    # ==========================================
    # STAFF AUTHENTICATION
    # ==========================================

    staff = auth.is_authenticated(
        st.session_state.get("auth_token")
    )

    if not staff or staff["role"] != "emp":
        st.error("You are not authorised to access this page.")
        st.stop()

    st.title("Riverside Gadgets - Staff Portal")

    # a message left by an action that ended with st.rerun()
    flash = st.session_state.pop("flash", None)
    if flash:
        st.success(flash)

    st.sidebar.success(
        f"Staff: {staff['full_name']}"
    )

    if st.sidebar.button("Log Out", width="stretch"):

        auth.logout_user(
            st.session_state.get("auth_token")
        )

        st.session_state.clear()
        st.query_params.clear()
        st.rerun()

    # ==========================================
    # NAVIGATION
    # ==========================================

    dashboard_tab, approval_tab, active_tab = st.tabs(
        [
            "Dashboard",
            "Pending Approval",
            "Active Requests"
        ]
    )

    # ==========================================
    # DASHBOARD
    # ==========================================

    with dashboard_tab:

        st.header("Work Dashboard")

        try:
            stats = support_requests.get_dashboard_stats()

        except Exception as error:
            st.error("Unable to load dashboard statistics.")
            st.exception(error)
            st.stop()

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Completed Last 7 Days",
            stats["completed_week"]
        )

        col2.metric(
            "Completed Yesterday",
            stats["completed_yesterday"]
        )

        col3.metric(
            "Completed Today",
            stats["completed_today"]
        )

        col4.metric(
            "Pending Today",
            stats["pending_today"]
        )

        st.divider()

        st.subheader("Recent Support Requests")

        try:
            requests = support_requests.get_requests()

            if not requests:
                st.info("There are currently no support requests.")

            else:

                for request in requests[:5]:

                    with st.container(border=True):

                        st.write(
                            f"**{request['order_id']}** - "
                            f"{request['customer_name']}"
                        )

                        st.write(
                            f"Request: {request['request_type'].replace('_', ' ').title()}"
                        )

                        st.write(
                            f"Status: {request['status'].replace('_', ' ').title()}"
                        )

                        st.caption(
                            f"Received: {request['created_at']:%d %b %Y, %I:%M %p}"
                        )

        except Exception:
            st.error("Unable to load recent requests.")

    # ==========================================
    # PENDING APPROVAL
    # ==========================================

    with approval_tab:

        st.header("Pending Approval")

        st.write(
            "Review customer support requests and decide whether "
            "they should be approved or rejected."
        )

        try:
            pending = support_requests.get_requests("pending")

            manager_cases = support_requests.get_requests(
                "manager_review"
            )

            team_lead_cases = support_requests.get_requests(
                "team_lead_review"
            )

        except Exception:
            st.error("Unable to retrieve support requests.")
            st.stop()

        st.subheader("Awaiting Staff Approval")

        if not pending:

            st.success("There are no requests awaiting staff approval.")

        else:

            for request in pending:

                with st.expander(
                    f"{request['order_id']} - "
                    f"{request['request_type'].replace('_', ' ').title()}",
                    expanded=True
                ):

                    st.write(
                        f"**Customer:** {request['customer_name']}"
                    )

                    st.write(
                        f"**Email:** {request['customer_email']}"
                    )

                    st.write(
                        f"**Description:** {request['description']}"
                    )

                    if request["refund_amount"] is not None:
                        st.write(
                            f"**Refund amount:** RM {request['refund_amount']:.2f}"
                        )

                    st.caption(
                        f"Submitted: {request['created_at']:%d %b %Y, %I:%M %p}"
                    )

                    # ---- a case written by the AI agent: the staff member decides on its e-mail
                    if request.get("source") == "ai":

                        if request.get("risk_reasons"):
                            st.warning(
                                "Why a person must check this: "
                                + request["risk_reasons"]
                            )

                        reply_text = st.text_area(
                            "Reply to send (edit if needed)",
                            value=request.get("ai_draft") or "",
                            key=f"draft_{request['request_id']}",
                            height=240
                        )

                        note = st.text_input(
                            "Note (optional)",
                            key=f"note_{request['request_id']}"
                        )

                        col1, col2 = st.columns(2)

                        with col1:

                            if st.button(
                                "Approve and send",
                                key=f"ai_approve_{request['request_id']}",
                                type="primary",
                                width="stretch"
                            ):

                                try:
                                    support_requests.decide_ai_request(
                                        request["request_id"],
                                        "approve",
                                        staff["customer_id"],
                                        reply_text,
                                        note
                                    )

                                    st.session_state.flash = (
                                        "The reply was sent to the customer."
                                    )
                                    st.rerun()

                                except ValueError as error:
                                    st.error(str(error))

                        with col2:

                            if st.button(
                                "Reject (send nothing)",
                                key=f"ai_reject_{request['request_id']}",
                                width="stretch"
                            ):

                                try:
                                    support_requests.decide_ai_request(
                                        request["request_id"],
                                        "reject",
                                        staff["customer_id"],
                                        None,
                                        note
                                    )

                                    st.session_state.flash = (
                                        "The case was rejected. No reply was sent."
                                    )
                                    st.rerun()

                                except ValueError as error:
                                    st.error(str(error))

                        continue

                    if request["request_type"] == "refund":
                        if request["refund_amount"] > 100:
                            st.error(
                                "This refund requires manager approval."
                            )
                            continue

                    col1, col2 = st.columns(2)

                    with col1:

                        if st.button(
                            "Approve",
                            key=f"approve_{request['request_id']}",
                            type="primary",
                            width="stretch"
                        ):

                            try:
                                support_requests.update_status(
                                    request["request_id"],
                                    "approved",
                                    staff["customer_id"]
                                )

                                st.success("Request approved.")
                                st.rerun()

                            except ValueError as error:
                                st.error(str(error))

                    with col2:

                        if st.button(
                            "Reject",
                            key=f"reject_{request['request_id']}",
                            width="stretch"
                        ):

                            try:
                                support_requests.update_status(
                                    request["request_id"],
                                    "rejected",
                                    staff["customer_id"]
                                )

                                st.success("Request rejected.")
                                st.rerun()

                            except ValueError as error:
                                st.error(str(error))

        # ======================================
        # MANAGER ESCALATIONS
        # ======================================

        st.divider()

        st.subheader("Requires Manager Approval")

        if not manager_cases:

            st.info("There are no requests awaiting manager approval.")

        for request in manager_cases:

            with st.expander(
                f"{request['order_id']} - Manager Review"
            ):

                st.write(f"Customer: {request['customer_name']}")
                st.write(f"Email: {request['customer_email']}")
                st.write(f"Description: {request['description']}")
                st.write(
                    f"Refund amount: RM {request['refund_amount']:.2f}"
                )

                st.warning(
                    "This refund exceeds RM100. "
                    "A support agent cannot approve it."
                )

        # ======================================
        # TEAM LEAD ESCALATIONS
        # ======================================

        st.divider()

        st.subheader("Requires Team Lead Attention")

        if not team_lead_cases:

            st.info("There are no requests awaiting team lead attention.")

        for request in team_lead_cases:

            with st.expander(
                f"{request['order_id']} - Team Lead Review"
            ):

                st.write(f"Customer: {request['customer_name']}")
                st.write(f"Email: {request['customer_email']}")
                st.write(f"Description: {request['description']}")

                st.error(
                    "Legal threats and chargebacks must be handled "
                    "by a human team lead. Do not argue or make promises."
                )

    # ==========================================
    # ACTIVE REQUESTS
    # ==========================================

    with active_tab:

        st.header("Active Support Requests")

        approved = support_requests.get_requests("approved")
        in_progress = support_requests.get_requests("in_progress")
        completed = support_requests.get_requests("completed")

        st.subheader("Approved - Ready to Process")

        if not approved:
            st.info("No approved requests waiting to be processed.")

        for request in approved:

            with st.container(border=True):

                st.write(
                    f"**{request['order_id']} - {request['customer_name']}**"
                )

                st.write(request["description"])

                if st.button(
                    "Start Processing",
                    key=f"start_{request['request_id']}"
                ):

                    support_requests.update_status(
                        request["request_id"],
                        "in_progress",
                        staff["customer_id"]
                    )

                    st.rerun()

        st.divider()

        st.subheader("Currently In Progress")

        if not in_progress:
            st.info("No requests are currently being processed.")

        for request in in_progress:

            with st.container(border=True):

                st.write(
                    f"**{request['order_id']} - {request['customer_name']}**"
                )

                st.write(request["description"])

                if st.button(
                    "Mark as Completed",
                    key=f"complete_{request['request_id']}"
                ):

                    support_requests.update_status(
                        request["request_id"],
                        "completed",
                        staff["customer_id"]
                    )

                    st.success("Support request completed.")
                    st.rerun()

        st.divider()

        st.subheader("Recently Completed")

        if not completed:
            st.info("No completed support requests yet.")

        for request in completed[:10]:

            st.write(
                f"**{request['order_id']}** - "
                f"{request['customer_name']} "
                f"({request['completed_at']:%d %b %Y, %I:%M %p})"
            )