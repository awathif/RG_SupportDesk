"""STEP 8: order_app.py - the customer's chat. (sign in first; the privacy notice and AI consent are given at account creation).
   create account / log in -> order number -> e-mail -> code -> order status and questions
   streamlit run frontend/order_app.py --server.port 8614 --server.address 127.0.0.1
"""
import os
import sys
import psycopg
import streamlit as st

# Get the project root directory
PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..")
)

# Add project root to Python path
sys.path.insert(0, PROJECT_ROOT)

from backend import privacy
from backend import auth
from backend import bootstrap
import customer_screen
import staff_screen

st.set_page_config(page_title="Riverside Gadgets Support Desk", page_icon=":speech_balloon:")

@st.cache_resource
def start_up():
    """Once per start of the app: make sure the tables and the default staff and customer accounts exist."""
    return bootstrap.run()


try:
    start_up()
except (psycopg.Error, RuntimeError) as error:
    st.error("The database is not ready. Run: python manage.py setup-db, then python manage.py check-db")
    st.caption(type(error).__name__)
    st.stop()

language = privacy.LANGUAGES[
    st.radio("Language / Bahasa", list(privacy.LANGUAGES),
             horizontal=True, key="language")
]

# ==========================================
# PASSWORD RESET PAGE
# ==========================================

reset_token = st.query_params.get("reset")

if reset_token:
    st.title("Reset your password")

    with st.form("reset_password_form"):
        new_password = st.text_input(
            "New password",
            type="password"
        )

        confirm_password = st.text_input(
            "Confirm new password",
            type="password"
        )

        submitted = st.form_submit_button(
            "Reset password",
            type="primary"
        )

    if submitted:
        if new_password != confirm_password:
            st.error("Passwords do not match.")

        else:
            try:
                auth.reset_password(reset_token, new_password)

                st.success(
                    "Password successfully changed. Please log in again."
                )

                st.query_params.clear()
                st.rerun()

            except auth.AuthError as error:
                st.error(str(error))

    st.stop()


# ==========================================
# CUSTOMER AUTHENTICATION
# ==========================================

user = auth.is_authenticated(
    st.session_state.get("auth_token")
)


# ==========================================
# ACCOUNT ACTIVATION SCREEN
# ==========================================

if st.session_state.get("pending_activation_id"):

    st.title("Activate your account")

    st.write(
        "We have sent a 6-digit activation code to "
        f"{st.session_state.pending_activation_email}."
    )

    with st.form("activation_form"):

        activation_code = st.text_input(
            "Enter your 6-digit activation code",
            max_chars=6
        )

        activate = st.form_submit_button(
            "Activate Account",
            type="primary"
        )

    if activate:

        try:
            auth.verify_activation(st.session_state.pending_activation_id, activation_code)

            st.session_state.pop("pending_activation_id", None)
            st.session_state.pop("pending_activation_email", None)

            st.session_state.account_activated_notice = True

            st.rerun()

        except auth.AuthError as error:
            st.error(str(error))

    if st.button("Resend activation code"):

        try:
            auth.resend_activation_code(
                st.session_state.pending_activation_email
            )

            st.success(
                "If your account is awaiting activation, "
                "a new code has been sent."
            )

        except auth.AuthError as error:
            st.error(str(error))

    st.stop()


if not user:

    st.title("Customer Account")
    st.write("Create an account or log in to access your orders and customer support.")

    if st.session_state.pop("account_activated_notice", False):
        st.success("Your account has been activated successfully! Please navigate to the Log In tab to access your account.")

    register_tab, login_tab = st.tabs(
        ["Create Account", "Log In"]
    )

    # --------------------------------------
    # CREATE ACCOUNT
    # --------------------------------------

    with register_tab:

        st.subheader("Create your account")

        with st.form("register_form"):

            full_name = st.text_input("Full name")

            email = st.text_input("Email address")

            password = st.text_input(
                "Password",
                type="password",
                help="Use at least 12 characters."
            )

            confirm_password = st.text_input(
                "Confirm password",
                type="password"
            )

            st.divider()

            st.subheader("Privacy Notice")

            with st.expander(
                "Read our Privacy Notice",
                expanded=True
            ):
                st.markdown(privacy.notice(language))

            acknowledge = st.checkbox(
                "I acknowledge that I have read the Privacy Notice."
            )

            ai_consent = st.checkbox(
                privacy.consent_wording(language)
            )

            register = st.form_submit_button(
                "Create Account",
                type="primary",
                width="stretch"
            )

        if register:

            if not acknowledge:
                st.error(
                    "Please acknowledge the Privacy Notice."
                )

            elif password != confirm_password:
                st.error("Passwords do not match.")

            else:
                try:
                    customer_id = auth.register_customer(full_name, email, password, language, ai_consent)

                    st.session_state.pending_activation_id = customer_id
                    st.session_state.pending_activation_email = email

                    st.success("Registration successful! Please check your email for your activation code.")

                    st.rerun()

                except auth.AuthError as error:
                    st.error(str(error))

    # --------------------------------------
    # LOG IN with forgot password link
    # --------------------------------------

    with login_tab:

        if st.session_state.get("show_forgot"):

            st.subheader("Forgot your password?")

            st.write(
                "Enter your registered email address. "
                "If an eligible account exists, we will send a password "
                f"reset link that works for {auth.RESET_MINUTES} minutes."
            )
            with st.form("forgot_password_form"):
                reset_email = st.text_input("Registered email address", key="reset_email")
                send_link = st.form_submit_button("Send Reset Link", type="primary", width="stretch")
            
            if send_link:
                try:
                    auth.request_password_reset(reset_email)
                except auth.AuthError as error:
                    # The limit is counted per address whether or not an account
                    # exists, so showing it does not reveal who is registered.
                    if "limit reached" in str(error):
                        st.warning(str(error))
                    else:
                        # Same answer for every other failure: no account hints.
                        st.success("If an eligible account exists, a reset link will be sent to its email address.")
                else:
                    st.success("If an eligible account exists, a reset link will be sent to its email address.")

            st.button(
                "Back to log in",
                type="tertiary",
                on_click=lambda: st.session_state.update(show_forgot=False)
            )

        else:
            st.subheader("Log In")

            with st.form("login_form"):
                login_email = st.text_input("Email address", key="login_email")
                login_password = st.text_input("Password", type="password", key="login_password")
                login = st.form_submit_button("Log In", type="primary", width="stretch")

            st.button(
                "Forgot password?",
                type="tertiary",
                on_click=lambda: st.session_state.update(show_forgot=True)
            )

            if login:
                try:
                    account = auth.authenticate_customer(login_email, login_password)
                    st.session_state.auth_token = (auth.create_session(account["customer_id"]))
                    
                    st.rerun()
                except auth.AuthError as error:
                    st.error(str(error))
    st.stop()

# ==========================================
# AUTHENTICATED USER
# ==========================================

if user["role"] == "customer":

    customer_screen.render()

elif user["role"] == "emp":

    staff_screen.render()

else:

    st.error("Invalid account role.")