"""bootstrap.py - everything the app needs on a fresh or restarted database: the tables and the default accounts.

The app runs this once when it starts (order_app.py). You can also run it by hand:  python bootstrap.py

Default accounts come from .env (DEFAULT_STAFF_* and DEFAULT_CUSTOMER_*). An account that already exists is NEVER
changed, so a password you changed later is not reset by a restart. Leave a password empty to skip that account.
"""
import logging
import os
import uuid

from . import auth
from . import db
from . import privacy

log = logging.getLogger("bootstrap")


def _setting(name: str, fallback: str = "") -> str:
    return os.environ.get(name, fallback).strip()


def ensure_account(role: str, full_name: str, email: str, password: str, language: str = "en") -> bool:
    """Create the account if its e-mail address is not registered yet. Returns True when it was created."""
    email = auth.validate_email(email)
    auth.validate_password(password)
    key = auth.email_key(email)
    with db.connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('bootstrap-accounts'))")   # two starts at once: one wins
        if conn.execute("SELECT 1 FROM customers WHERE email_hash = %s", (key,)).fetchone():
            return False
        customer_id = str(uuid.uuid4())
        conn.execute(
            """INSERT INTO customers (customer_id, full_name, email, email_hash, password_hash, role, is_active)
               VALUES (%s, %s, %s, %s, %s, %s, true)""",
            (customer_id, full_name, email, key, auth.password_hasher.hash(password), role))
        if role == "customer":
            # the same records a sign-up leaves: notice acknowledged and AI chat agreed
            ref, version = f"account:{customer_id}", privacy._save_notice(conn)
            conn.execute("""INSERT INTO acknowledgements (session_ref, email_hash, notice_version, language)
                            VALUES (%s, %s, %s, %s)""", (ref, key, version, language))
            conn.execute("""INSERT INTO consents (session_ref, email_hash, purpose, notice_version, language)
                            VALUES (%s, %s, 'ai_chat', %s, %s)""", (ref, key, version, language))
        privacy.record(conn, email, None, "default_account_created")
    return True


def default_accounts() -> list[tuple]:
    return [
        ("emp", _setting("DEFAULT_STAFF_NAME", "Support Staff"),
         _setting("DEFAULT_STAFF_EMAIL"), _setting("DEFAULT_STAFF_PASSWORD")),
        ("customer", _setting("DEFAULT_CUSTOMER_NAME", "Demo Customer"),
         _setting("DEFAULT_CUSTOMER_EMAIL"), _setting("DEFAULT_CUSTOMER_PASSWORD")),
    ]


def run() -> list[str]:
    """Tables first, then the default accounts. Returns what was created (for the console)."""
    db.create_tables()
    made = []
    for role, name, email, password in default_accounts():
        if not (email and password):
            log.warning("no default %s account: set DEFAULT_%s_EMAIL and _PASSWORD in .env",
                        role, "STAFF" if role == "emp" else "CUSTOMER")
            continue
        if ensure_account(role, name, email, password):
            made.append(f"{role}: {email}")
    return made


if __name__ == "__main__":
    created = run()
    print("Tables are ready.")
    print("Created: " + (", ".join(created) if created else "nothing new (the default accounts already exist)."))
