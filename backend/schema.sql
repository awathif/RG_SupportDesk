-- STEP 2: the tables. Safe to run again.
-- No account, no password, no IC number, no name, no chat messages. E-mail addresses are kept only as a keyed
-- fingerprint (HMAC). A chat is known by a random reference until the customer verifies an order.

-- one-time codes that prove the person can read the e-mail address on the order
CREATE TABLE IF NOT EXISTS challenges (
    id              text PRIMARY KEY,
    email_hash      text NOT NULL,
    order_id        text,                                -- empty when the details did not match an order
    code_hash       text NOT NULL,
    tries           int NOT NULL DEFAULT 0,
    used            boolean NOT NULL DEFAULT false,
    created_at      timestamptz NOT NULL DEFAULT now(),
    expires_at      timestamptz NOT NULL
);

CREATE INDEX IF NOT EXISTS challenges_by_email ON challenges (email_hash, created_at);

-- the exact wording a person saw, saved once per version
CREATE TABLE IF NOT EXISTS notices (
    version         text PRIMARY KEY,
    body            text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

-- proof that the notice was shown at the first chat and a choice was made
CREATE TABLE IF NOT EXISTS acknowledgements (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_ref     text NOT NULL,                       -- random, one per chat
    email_hash      text,                                -- filled in after the order is verified
    order_id        text,
    notice_version  text NOT NULL REFERENCES notices(version),
    language        text NOT NULL CHECK (language IN ('en', 'ms')),
    recorded_at     timestamptz NOT NULL DEFAULT now()
);

-- consent records (Regulations 2013, reg 3: recorded, maintained, and the business must be able to prove it)
CREATE TABLE IF NOT EXISTS consents (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_ref     text NOT NULL,
    email_hash      text,
    order_id        text,
    purpose         text NOT NULL CHECK (purpose = 'ai_chat'),
    notice_version  text NOT NULL REFERENCES notices(version),
    language        text NOT NULL CHECK (language IN ('en', 'ms')),
    given_at        timestamptz NOT NULL DEFAULT now(),
    withdrawn_at    timestamptz
);

CREATE INDEX IF NOT EXISTS consents_by_session ON consents (session_ref, id);
CREATE INDEX IF NOT EXISTS consents_by_email ON consents (email_hash);

-- who did what, and when: for security checks and for investigating a data breach
CREATE TABLE IF NOT EXISTS access_log (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_hash      text NOT NULL,
    order_id        text,
    event           text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS log_by_email ON access_log (email_hash, created_at);


-- ==========================================
-- CUSTOMER ACCOUNTS
-- ==========================================

CREATE TABLE IF NOT EXISTS customers (
    customer_id     text PRIMARY KEY,
    full_name       text NOT NULL,
    email           text NOT NULL UNIQUE,
    email_hash      text NOT NULL UNIQUE,
    password_hash   text NOT NULL,
    role            VARCHAR(10) NOT NULL DEFAULT 'customer' CHECK (role IN ('customer', 'emp')),
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);

-- ==========================================
-- LOGIN ATTEMPTS
-- ==========================================

CREATE TABLE IF NOT EXISTS login_attempts (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_hash      text NOT NULL,
    successful      boolean NOT NULL DEFAULT false,
    attempted_at    timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS login_attempts_by_email
ON login_attempts (email_hash, attempted_at);

-- ==========================================
-- PASSWORD RESET REQUESTS
-- ==========================================

CREATE TABLE IF NOT EXISTS password_reset_requests (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email_hash      text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS reset_requests_by_email
ON password_reset_requests (email_hash, created_at);

-- ==========================================
-- PASSWORD RESET TOKENS
-- ==========================================

CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id     text NOT NULL REFERENCES customers(customer_id),
    token_hash      text NOT NULL UNIQUE,
    expires_at      timestamptz NOT NULL,
    used_at         timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS reset_tokens_by_customer
ON password_reset_tokens (customer_id, created_at);

-- ==========================================
-- AUTHENTICATED SESSIONS
-- ==========================================

CREATE TABLE IF NOT EXISTS auth_sessions (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id     text NOT NULL REFERENCES customers(customer_id),
    token_hash      text NOT NULL UNIQUE,
    created_at      timestamptz NOT NULL DEFAULT now(),
    expires_at      timestamptz NOT NULL,
    revoked_at      timestamptz
);

CREATE INDEX IF NOT EXISTS auth_sessions_by_customer
ON auth_sessions (customer_id, expires_at);


-- ==========================================
-- ACCOUNT ACTIVATION CODES
-- ==========================================

CREATE TABLE IF NOT EXISTS account_activation_codes (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id TEXT NOT NULL REFERENCES customers(customer_id),
    code_hash TEXT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS activation_codes_by_customer
ON account_activation_codes (customer_id, created_at);


-- ==========================================
-- CUSTOMER SUPPORT REQUESTS
-- ==========================================

CREATE TABLE IF NOT EXISTS support_requests (
    request_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    order_id TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    customer_email TEXT NOT NULL,

    request_type VARCHAR(30) NOT NULL CHECK (
        request_type IN (
            'refund',
            'replacement',
            'damaged_item',
            'warranty',
            'shipping',
            'other',
            'legal'
        )
    ),

    description TEXT NOT NULL,

    refund_amount NUMERIC(10,2),

    status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (
        status IN (
            'pending',
            'approved',
            'rejected',
            'in_progress',
            'completed',
            'manager_review',
            'team_lead_review'
        )
    ),

    assigned_staff_id TEXT REFERENCES customers(customer_id),

    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS support_requests_status_idx
ON support_requests(status, created_at);

CREATE INDEX IF NOT EXISTS support_requests_order_idx
ON support_requests(order_id);

CREATE INDEX IF NOT EXISTS support_requests_completed_idx
ON support_requests(completed_at);

-- ==========================================
-- AI CASES (from the customer chat) USE THE SAME QUEUE AS THE STAFF SCREEN
-- ==========================================
-- source: 'form' = a request typed on a form, 'ai' = the support agent in the chat
-- ai_draft: the e-mail the agent wrote; final_reply: what was really sent; staff_note: why a person rejected it
ALTER TABLE support_requests ADD COLUMN IF NOT EXISTS source text NOT NULL DEFAULT 'form';
ALTER TABLE support_requests ADD COLUMN IF NOT EXISTS ai_draft text;
ALTER TABLE support_requests ADD COLUMN IF NOT EXISTS risk_reasons text;
ALTER TABLE support_requests ADD COLUMN IF NOT EXISTS final_reply text;
ALTER TABLE support_requests ADD COLUMN IF NOT EXISTS staff_note text;
