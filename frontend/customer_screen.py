"""customer_screen.py - what a logged-in customer sees: their own orders, then a chat about the one they choose.

No order number, e-mail or code is asked here: the person is already logged in, and the account's e-mail address was
confirmed when the account was activated. The orders shown are the ones whose e-mail address is the account's.
"""
import json
import time
import secrets

import psycopg
import streamlit as st

from backend import auth
from backend import chat
from backend import db
from backend import privacy
from backend import tools


WORDS = {
    "en": {
        "title": "Your orders",
        "end": "Choose another order",
        "pick": "Hello! Here are your orders. Choose the one you want to ask about.",
        "no_orders": "I did not find any orders for the e-mail address of this account. If you ordered with a "
                     "different address, please contact us.",
        "chosen": "Order selected:",
        "ask_ai": "You can now ask about this order.",
        "no_ai": "The AI chat is off, so here is your order from our records:",
        "withdraw": "Withdraw my consent",
        "withdrawn": "Consent withdrawn. The AI chat is off.",
        "download": "Download my data",
        "hint_ask": "Ask about this order",
        "hint_pick": "Choose an order above first"
    },
    "ms": {
        "title": "Pesanan anda",
        "end": "Pilih pesanan lain",
        "pick": "Helo! Ini pesanan anda. Pilih pesanan yang anda mahu tanya.",
        "no_orders": "Saya tidak menjumpai sebarang pesanan untuk alamat e-mel akaun ini. Jika anda membuat pesanan "
                     "dengan alamat lain, sila hubungi kami.",
        "chosen": "Pesanan dipilih:",
        "ask_ai": "Anda boleh bertanya tentang pesanan ini.",
        "no_ai": "Sembang AI dimatikan, jadi ini pesanan anda daripada rekod kami:",
        "withdraw": "Tarik balik persetujuan",
        "withdrawn": "Persetujuan ditarik balik. Sembang AI dimatikan.",
        "download": "Muat turun data saya",
        "hint_ask": "Tanya tentang pesanan ini",
        "hint_pick": "Pilih pesanan di atas dahulu"
    }
}


def my_orders(email: str) -> list[dict]:
    """The orders of this e-mail address, newest first."""
    orders = json.loads((tools.DATA / "orders.json").read_text(encoding="utf-8"))
    mine = [o for o in orders if o["customer_email"].lower() == email.strip().lower()]
    return sorted(mine, key=lambda o: o["ordered_days_ago"])


def render():

    customer = auth.is_authenticated(
        st.session_state.get("auth_token")
    )

    # Never allow staff into the customer interface.
    if not customer or customer["role"] != "customer":
        st.error("You are not authorised to access this page.")
        st.stop()

    st.sidebar.success(
        f"Logged in as {customer['full_name']}"
    )

    if st.sidebar.button("Log Out", width="stretch"):
        auth.logout_user(st.session_state.get("auth_token"))
        st.session_state.clear()
        st.query_params.clear()
        st.rerun()

    language = privacy.LANGUAGES[st.session_state.get("language", "English")]
    T = WORDS[language]

    @st.cache_resource(ttl=3600)
    def housekeeping():
        privacy.purge()

    if privacy.problems():
        st.error("This page is not set up yet. Run: python manage.py check-db")
        st.stop()

    try:
        with db.connect() as conn:
            conn.execute(
                "SELECT 1 FROM notices, acknowledgements, consents, access_log, support_requests LIMIT 1"
            )
        housekeeping()
    except (psycopg.Error, RuntimeError):
        st.error("The database is not ready. Run: python manage.py check-db")
        st.stop()

    state = st.session_state

    SESSION_KEYS = (
        "step", "ref", "messages", "history",
        "order_id", "email", "seen", "chat_id"
    )

    def end_chat():
        for name in SESSION_KEYS:
            state.pop(name, None)

    if "step" in state and time.time() - state.get("seen", 0) > privacy.IDLE_MINUTES * 60:
        end_chat()

    if "step" not in state:
        state.step = "pick"                               # pick -> ready
        state.ref = f"account:{customer['customer_id']}"
        state.email = customer["email"].strip().lower()   # the account's own address, confirmed at activation
        state.chat_id = secrets.token_hex(8)
        state.seen = time.time()
        state.messages = []
        state.history = []

    def say(text, who="assistant"):
        state.messages.append((who, text))

    def current_order():
        """Looked up again every time, and only among this account's orders."""
        return next((o for o in my_orders(state.email) if o["order_id"] == state.get("order_id")), None)

    def choose(order_id):
        state.seen = time.time()
        if not any(o["order_id"] == order_id for o in my_orders(state.email)):
            return
        state.order_id = order_id
        state.step = "ready"
        state.history = []
        state.messages = []
        privacy.log(state.email, order_id, "order_selected")
        say(f"{T['chosen']}\n{tools.describe_order(current_order())}")
        if privacy.has_consent(state.ref):
            say(T["ask_ai"])

    def back_to_orders():
        state.step = "pick"
        state.order_id = None
        state.messages = []
        state.history = []
        state.seen = time.time()

    def received():

        text = (state.typed or "").strip()
        state.seen = time.time()
        order = current_order()

        if state.step != "ready" or not order:
            return

        if not privacy.has_consent(state.ref):

            say(chat.scrub(text, order), "user")
            say(f"{T['no_ai']}\n{tools.describe_order(order)}")

        else:

            try:
                with st.spinner("..."):
                    sent, reply = chat.ask(
                        order,
                        state.email,
                        state.ref,
                        text,
                        state.history,
                        trace_id=state.chat_id
                    )

                say(sent, "user")
                say(reply)

                state.history += [
                    {"role": "customer", "content": sent},
                    {"role": "agent", "content": reply}
                ]

            except chat.ChatError as error:
                say(str(error))

    def take_back():
        privacy.withdraw(
            state.ref,
            customer["email"],
            state.get("order_id")
        )
        state.history = []
        say(T["withdrawn"])

    st.title(T["title"])

    orders = my_orders(state.email)

    window = st.container(height=460)

    with window:
        if state.step == "pick":
            with st.chat_message("assistant"):
                if orders:
                    st.text(T["pick"])
                    for order in orders:
                        st.text(tools.describe_order(order))
                else:
                    st.text(T["no_orders"])
        else:
            for who, message in state.messages:
                with st.chat_message(who):
                    st.text(message)

    if state.step == "pick":

        for order in orders:
            st.button(
                f"{order['order_id']} - {order['item']}",
                key=f"pick_{order['order_id']}",
                on_click=choose,
                args=(order["order_id"],),
                width="stretch"
            )

    else:

        order = current_order()

        if not order:
            end_chat()
            st.rerun()

        st.button(T["end"], on_click=back_to_orders)

        if privacy.has_consent(state.ref):
            st.button(T["withdraw"], on_click=take_back)
        else:
            st.info(
                "AI-assisted support is not enabled for this account. "
                "You can continue checking your order without AI."
            )

        st.download_button(
            T["download"],
            json.dumps(
                privacy.export(state.email, order),
                indent=2,
                ensure_ascii=False
            ),
            "my_data.json",
            "application/json",
            on_click=privacy.log,
            args=(
                state.email,
                state.order_id,
                "data_downloaded"
            )
        )

    st.chat_input(
        T["hint_ask"] if state.step == "ready" else T["hint_pick"],
        key="typed",
        on_submit=received,
        max_chars=chat.MAX_QUESTION,
        disabled=state.step != "ready"
    )