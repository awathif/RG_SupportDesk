
import hashlib
import re
import secrets
import uuid
from datetime import timedelta

from . import db
from . import privacy
from . import gmail_tool

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError


# Argon2id password hashing
password_hasher = PasswordHasher()

EMAIL_PATTERN = re.compile(
    r"[^@\s,;<>\"]+@[^@\s,;<>\"]+\.[A-Za-z]{2,}"
)

ACTIVATION_MINUTES = 10
ACTIVATION_MAX_ATTEMPTS = 5
SESSION_HOURS = 12
RESET_MINUTES = 10
MAX_LOGIN_ATTEMPTS = 3
LOGIN_WINDOW_SECONDS = 60
MAX_RESET_REQUESTS = 3


class AuthError(Exception):
    pass


def email_key(email: str) -> str:
    return privacy.fingerprint(email.strip().lower())


def validate_email(email: str) -> str:
    email = (email or "").strip().lower()

    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        raise AuthError("Please enter a valid email address.")

    return email


def validate_password(password: str):
    if len(password) < 12:
        raise AuthError("Password must contain at least 12 characters.")

    if len(password) > 1024:
        raise AuthError("Password is too long.")


# ==========================================
# ACCOUNT REGISTRATION
# ==========================================


def register_customer(
    full_name: str,
    email: str,
    password: str,
    language: str,
    ai_consent: bool
) -> str:

    full_name = (full_name or "").strip()
    email = validate_email(email)
    validate_password(password)

    if not full_name or len(full_name) > 150:
        raise AuthError("Please enter a valid full name.")

    if language not in ("en", "ms"):
        raise AuthError("Invalid language selection.")

    customer_id = str(uuid.uuid4())
    hashed_password = password_hasher.hash(password)
    hashed_email = email_key(email)

    code = f"{secrets.randbelow(1_000_000):06d}"
    code_hash = privacy.fingerprint(
        f"activation:{customer_id}:{code}"
    )

    account_ref = f"account:{customer_id}"

    try:
        with db.connect() as conn:

            conn.execute(
                """
                INSERT INTO customers
                    (customer_id, full_name, email,
                     email_hash, password_hash, is_active)
                VALUES (%s, %s, %s, %s, %s, false)
                """,
                (
                    customer_id,
                    full_name,
                    email,
                    hashed_email,
                    hashed_password
                )
            )

            # Record privacy notice acknowledgement.
            version = privacy._save_notice(conn)

            conn.execute(
                """
                INSERT INTO acknowledgements
                    (session_ref, email_hash, notice_version, language)
                VALUES (%s, %s, %s, %s)
                """,
                (account_ref, hashed_email, version, language)
            )

            # Optional AI consent.
            if ai_consent:
                conn.execute(
                    """
                    INSERT INTO consents
                        (session_ref, email_hash, purpose,
                         notice_version, language)
                    VALUES (%s, %s, 'ai_chat', %s, %s)
                    """,
                    (account_ref, hashed_email, version, language)
                )

            # Store activation code hash, not the actual code.
            conn.execute(
                """
                INSERT INTO account_activation_codes
                    (customer_id, code_hash, expires_at)
                VALUES (%s, %s, now() + make_interval(mins => %s))
                """,
                (customer_id, code_hash, ACTIVATION_MINUTES)
            )

            privacy.record(
                conn, email, None, "account_created"
            )

    except Exception as error:
        if "unique" in str(error).lower():
            raise AuthError(
                "An account with this email already exists."
            ) from None
        raise

    # Send activation email after the database transaction commits.
    try:
        gmail_tool.send_email(
            email,
            "Activate your Support Desk account",
            f"""
Hello {full_name},

Thank you for registering.

Your account activation code is:

{code}

This code expires in {ACTIVATION_MINUTES} minutes.

If you did not create this account, please ignore this email.
"""
        )

    except gmail_tool.MailError:
        raise AuthError(
            "Your account was created but the activation email "
            "could not be sent. Please request another activation code."
        ) from None

    return customer_id



def verify_activation(customer_id: str, code: str) -> bool:

    code = (code or "").strip()

    if not re.fullmatch(r"\d{6}", code):
        raise AuthError("Enter a valid 6-digit activation code.")

    invalid = False

    with db.connect() as conn:

        row = conn.execute(
            """
            SELECT id, code_hash
            FROM account_activation_codes
            WHERE customer_id = %s
              AND used_at IS NULL
              AND expires_at > now()
              AND attempts < %s
            ORDER BY created_at DESC
            LIMIT 1
            FOR UPDATE
            """,
            (customer_id, ACTIVATION_MAX_ATTEMPTS)
        ).fetchone()

        if not row:
            invalid = True

        else:
            expected = privacy.fingerprint(
                f"activation:{customer_id}:{code}"
            )

            if not secrets.compare_digest(
                row["code_hash"], expected
            ):
                conn.execute(
                    """
                    UPDATE account_activation_codes
                    SET attempts = attempts + 1
                    WHERE id = %s
                    """,
                    (row["id"],)
                )
                invalid = True

            else:
                conn.execute(
                    """
                    UPDATE account_activation_codes
                    SET used_at = now()
                    WHERE id = %s
                    """,
                    (row["id"],)
                )

                conn.execute(
                    """
                    UPDATE customers
                    SET is_active = true,
                        updated_at = now()
                    WHERE customer_id = %s
                    """,
                    (customer_id,)
                )

                customer = conn.execute(
                    """
                    SELECT email FROM customers
                    WHERE customer_id = %s
                    """,
                    (customer_id,)
                ).fetchone()

                privacy.record(
                    conn,
                    customer["email"],
                    None,
                    "account_activated"
                )

    # Raise AFTER the transaction commits.
    if invalid:
        raise AuthError(
            "Incorrect or expired activation code."
        )

    return True


def resend_activation_code(email: str):

    email = validate_email(email)
    key = email_key(email)

    with db.connect() as conn:

        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            ("activation:" + key,)
        )

        customer = conn.execute(
            """
            SELECT customer_id, full_name
            FROM customers
            WHERE email_hash = %s
              AND is_active = false
            """,
            (key,)
        ).fetchone()

        if not customer:
            return

        # Limit activation email requests to three per day.
        requests = conn.execute(
            """
            SELECT count(*) AS total
            FROM account_activation_codes
            WHERE customer_id = %s
              AND created_at > now() - interval '24 hours'
            """,
            (customer["customer_id"],)
        ).fetchone()["total"]

        if requests >= 3:
            raise AuthError(
                "You have requested too many activation codes. "
                "Please try again later."
            )

        code = f"{secrets.randbelow(1_000_000):06d}"

        code_hash = privacy.fingerprint(
            f"activation:{customer['customer_id']}:{code}"
        )

        conn.execute(
            """
            UPDATE account_activation_codes
            SET used_at = now()
            WHERE customer_id = %s AND used_at IS NULL
            """,
            (customer["customer_id"],)
        )

        conn.execute(
            """
            INSERT INTO account_activation_codes
                (customer_id, code_hash, expires_at)
            VALUES (%s, %s, now() + make_interval(mins => %s))
            """,
            (
                customer["customer_id"],
                code_hash,
                ACTIVATION_MINUTES
            )
        )

    gmail_tool.send_email(
        email,
        "Your new account activation code",
        f"""
Hello {customer['full_name']},

Your new activation code is:

{code}

This code expires in {ACTIVATION_MINUTES} minutes.

Your previous activation code is no longer valid.
"""
    )


# ==========================================
# LOGIN
# ==========================================

def authenticate_customer(email: str, password: str) -> dict:

    email = validate_email(email)
    key = email_key(email)

    with db.connect() as conn:

        # Serialize login checks for this account.
        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            ("login:" + key,)
        )

        attempts = conn.execute(
            """
            SELECT count(*) AS total
            FROM login_attempts
            WHERE email_hash = %s
              AND successful = false
              AND attempted_at >
                  now() - make_interval(secs => %s)
            """,
            (key, LOGIN_WINDOW_SECONDS)
        ).fetchone()["total"]

        if attempts >= MAX_LOGIN_ATTEMPTS:
            raise AuthError(
                "Too many incorrect attempts. Please wait one minute."
            )

        customer = conn.execute(
            """
            SELECT customer_id, full_name, email, password_hash, role
            FROM customers
            WHERE email_hash = %s AND is_active = true
            """,
            (key,)
        ).fetchone()

        valid = False

        if customer:
            try:
                valid = password_hasher.verify(
                    customer["password_hash"], password
                )
            except (VerifyMismatchError, VerificationError):
                valid = False

        if valid and customer:
            conn.execute(
                """
                INSERT INTO login_attempts
                    (email_hash, successful)
                VALUES (%s, true)
                """,
                (key,)
            )

            conn.execute(
                """
                DELETE FROM login_attempts
                WHERE email_hash = %s AND successful = false
                """,
                (key,)
            )

            return dict(customer)

        # Record unsuccessful attempts even for unknown emails.
        conn.execute(
            """
            INSERT INTO login_attempts
                (email_hash, successful)
            VALUES (%s, false)
            """,
            (key,)
        )

        raise AuthError("Invalid email or password.")


# ==========================================
# SERVER-SIDE LOGIN SESSION
# ==========================================

def create_session(customer_id: str) -> str:

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO auth_sessions
                (customer_id, token_hash, expires_at)
            VALUES (%s, %s, now() + make_interval(hours => %s))
            """,
            (customer_id, token_hash, SESSION_HOURS)
        )

    return token


def is_authenticated(token: str | None) -> dict | None:

    if not token:
        return None

    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with db.connect() as conn:
        customer = conn.execute(
            """
            SELECT c.customer_id, c.full_name, c.email, c.role
            FROM auth_sessions s
            JOIN customers c ON c.customer_id = s.customer_id
            WHERE s.token_hash = %s
              AND s.revoked_at IS NULL
              AND s.expires_at > now()
              AND c.is_active = true
            """,
            (token_hash,)
        ).fetchone()

    return dict(customer) if customer else None


def logout_user(token: str | None):

    if not token:
        return

    token_hash = hashlib.sha256(token.encode()).hexdigest()

    with db.connect() as conn:
        conn.execute(
            """
            UPDATE auth_sessions
            SET revoked_at = now()
            WHERE token_hash = %s
              AND revoked_at IS NULL
            """,
            (token_hash,)
        )


# ==========================================
# FORGOT PASSWORD
# ==========================================

def request_password_reset(email: str):

    email = validate_email(email)
    key = email_key(email)

    with db.connect() as conn:

        conn.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            ("reset:" + key,)
        )

        requests = conn.execute(
            """
            SELECT count(*) AS total
            FROM password_reset_requests
            WHERE email_hash = %s
              AND created_at > now() - interval '24 hours'
            """,
            (key,)
        ).fetchone()["total"]

        if requests >= MAX_RESET_REQUESTS:
            raise AuthError(
                "Password reset limit reached. Please try again later."
            )

        conn.execute(
            """
            INSERT INTO password_reset_requests (email_hash)
            VALUES (%s)
            """,
            (key,)
        )

        customer = conn.execute(
            """
            SELECT customer_id
            FROM customers
            WHERE email_hash = %s AND is_active = true
            """,
            (key,)
        ).fetchone()

        if not customer:
            return

        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()

        conn.execute(
            """
            UPDATE password_reset_tokens
            SET used_at = now()
            WHERE customer_id = %s AND used_at IS NULL
            """,
            (customer["customer_id"],)
        )

        conn.execute(
            """
            INSERT INTO password_reset_tokens
                (customer_id, token_hash, expires_at)
            VALUES (%s, %s, now() + make_interval(mins => %s))
            """,
            (customer["customer_id"], token_hash, RESET_MINUTES)
        )

    # Do not construct reset links from untrusted request headers.
    import os

    base_url = os.environ.get("APP_BASE_URL", "").rstrip("/")

    if not base_url.startswith("https://"):
        raise AuthError("Secure application URL is not configured.")

    reset_link = f"{base_url}/?reset={token}"

    try:
        gmail_tool.send_email(
            email,
            "Reset your Support Desk password",
            f"""
Hello,

We received a request to reset your password.

Use the link below to reset it:

{reset_link}

This link expires in 10 minutes and can only be used once.

If you did not request this, please ignore this email.
"""
        )
    except gmail_tool.MailError:
        # Invalidate the token if delivery fails.
        with db.connect() as conn:
            conn.execute(
                """
                UPDATE password_reset_tokens
                SET used_at = now()
                WHERE token_hash = %s AND used_at IS NULL
                """,
                (token_hash,)
            )
        raise AuthError(
            "Unable to send the reset email. Please try again later."
        ) from None


def reset_password(token: str, new_password: str):

    validate_password(new_password)

    token_hash = hashlib.sha256(
        (token or "").encode()
    ).hexdigest()

    new_hash = password_hasher.hash(new_password)

    with db.connect() as conn:

        reset = conn.execute(
            """
            SELECT id, customer_id
            FROM password_reset_tokens
            WHERE token_hash = %s
              AND used_at IS NULL
              AND expires_at > now()
            FOR UPDATE
            """,
            (token_hash,)
        ).fetchone()

        if not reset:
            raise AuthError(
                "This password reset link is invalid or expired."
            )

        conn.execute(
            """
            UPDATE customers
            SET password_hash = %s, updated_at = now()
            WHERE customer_id = %s
            """,
            (new_hash, reset["customer_id"])
        )

        conn.execute(
            """
            UPDATE password_reset_tokens
            SET used_at = now()
            WHERE customer_id = %s AND used_at IS NULL
            """,
            (reset["customer_id"],)
        )

        # Log out existing devices after password reset.
        conn.execute(
            """
            UPDATE auth_sessions
            SET revoked_at = now()
            WHERE customer_id = %s AND revoked_at IS NULL
            """,
            (reset["customer_id"],)
        )

        customer = conn.execute(
            """
            SELECT email
            FROM customers
            WHERE customer_id = %s
            """,
            (reset["customer_id"],)
        ).fetchone()

        privacy.record(
            conn, customer["email"], None, "password_reset"
        )
