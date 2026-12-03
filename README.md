# Riverside Gadgets Support Desk

A Streamlit support desk prototype for customers and support staff. Customers can sign in, view their own sample orders, ask an AI about order status, and submit formal support requests. Staff review held cases and approve or reject replies.

## Contents

- [Overview](#overview)
- [Features and limits](#features-and-limits)
- [Tech Stack](#tech-stack)
- [Setup with Windows](#setup-with-windows)
- [Architecture and workflow](#architecture-and-workflow)
- [Repository structure](#repository-structure)
- [Screenshots](#screenshots)
- [Model Declaration](#model-declaration)
- [Evaluation Report](#evaluation-report)
- [License](#license)

## Overview

**Objective:** Riverside Gadgets Support Desk aims to streamline customer support by providing an AI-powered platform that helps customers get quick, accurate answers about their orders while reducing the workload of support staff. It serves both customers seeking order assistance and staff responsible for handling support requests, with the goal of delivering efficient, reliable, and secure customer service.

**Functions:** Customers can sign in, view their own orders, ask the AI assistant about order status and common support issues, and submit formal support requests. Support staff can review cases flagged for human attention and approve or reject AI-generated replies before they are sent to customers.

## Features and limits

- Customer and staff roles; account creation/activation, login and password reset.
- English and Bahasa Malaysia order chat, order lookup, policy-based ticket drafting, staff review queue and Gmail delivery.
- Input screening/redaction, output checks, refund limits, risk routing and Langfuse callback tracing.
- **Prototype limits:** orders and shop policies are static JSON/Markdown, not a live shop system. The model can be wrong; this is not a production-ready helpdesk or a legal/PDPA compliance certification. It does not process payments or directly change orders.

## Tech Stack

| Tool | Version | Use |
|---|---:|---|
| Python | 3.14.9 (dependency resolution checked) | Runtime |
| Streamlit | 1.67.0 | Web UI |
| LangGraph | 1.2.25 | Chat and ticket workflows |
| LangChain / Core | 1.5.2 / 1.8.5 | Model interface and callbacks |
| langchain-openai / OpenAI SDK | 1.8.5 / 2.54.0 | OpenAI provider integration |
| PostgreSQL / Psycopg | PostgreSQL 16 recommended / 3.3.6 | Relational storage and database access |
| Pydantic | 2.14.1 | Structured model output |
| argon2-cffi | 25.1.0 | Password hashing |
| Langfuse | 3.12.1 | LLM tracing |
| python-dotenv | 1.2.4 | Local environment settings |


## Setup with Windows

Follow these instructions to set up and run the Riverside Gadgets Support Desk prototype on a Windows machine.

**Prerequisites**

Before starting, make sure you have installed the following:

- **Anaconda or Miniconda** – Used to create and manage the Python environment.
- **Python 3.14.x** – Installed through official website.
- **PostgreSQL 16** – Used to store customer accounts, staff accounts, orders, and support requests.
- **Git** (optional) – Required if you are cloning the project repository.
- **OpenAI API key** – Required for the AI-powered support assistant.
- **Gmail account** – Required for email functionality. A Gmail App Password is needed instead of your normal account password.

Verify that Conda and PostgreSQL are installed:

```powershell
conda --version
```

```powershell
psql --version
```

If either command is not recognised, check your installation and system PATH configuration.

---

## Step 1: Set up the Conda environment

Open Anaconda Prompt or Command Prompt and create a new Conda environment with Python 3.14:

```powershell
conda create -n riverside-support python=3.14 -y
```

Activate the environment:

```powershell
conda activate riverside-support
```

Once activated, your terminal should display `(riverside-support)`. Next, install `uv`, a fast Python package installer:

```powershell
python -m pip install uv
```

Verify that `uv` is installed:

```powershell
uv --version
```

Install the project's dependencies using `uv`:

```powershell
uv pip install -r requirements.txt
```

**Note:** Activate the Conda environment before installing dependencies or running the application. For future sessions, use:

```powershell
conda activate riverside-support
```

---

## Step 2: Configure environment variables

The application uses environment variables to store configuration values and sensitive credentials.

Create a new file named .env in the project folder and copy the content of example environment file .env.example into the new environment file .env. Open `.env` using a text editor such as Visual Studio Code or Notepad.

Before running the application, ensure the environment template has been updated to include all settings expected by the code.

### 2.1 Application settings

Configure the application URL using:

```env
APP_BASE_URL=http://127.0.0.1:8614
```

### 2.2 Default account settings

Add the following variables if they are missing:

```env
DEFAULT_STAFF_NAME=Support Staff
DEFAULT_STAFF_EMAIL=staff@riverside.test
DEFAULT_STAFF_PASSWORD=Your-Test-Password

DEFAULT_CUSTOMER_NAME=Demo Customer
DEFAULT_CUSTOMER_EMAIL=mei@example.test
DEFAULT_CUSTOMER_PASSWORD=Your-Test-Password
```

These settings are used by `backend/bootstrap.py` to create default staff and customer accounts when the application starts.

Use unique passwords of at least 12 characters. These accounts are intended for local testing only.

### 2.3 Database settings

Configure the PostgreSQL connection details using the variable names expected by the backend.

For example:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=riverside_gadgets
DB_USER=your_database_user
DB_PASSWORD=your_database_password
```

Ensure that the database user exists and has the required permissions.

### 2.4 OpenAI settings

To create OpenAI API Key, in OpenAI API Platform website, go to API Keys tab and create a new secret key. Copy the key and save it somewhere secure and accessible for only you. Configure the OpenAI API connection:

```env
LLM_PROVIDER=openai
LLM_MODEL=your_supported_model_name
OPENAI_API_KEY=your_openai_api_key
```

Replace the model name with one supported by your OpenAI API account and the project's implementation.

### 2.5 Gmail settings

Configure the Gmail account used for sending support emails:

```env
GMAIL_ADDRESS=your_test_gmail@gmail.com
GMAIL_APP_PASSWORD=your_gmail_app_password
```

To generate a Gmail App Password:

1. Sign in to your Google Account.
2. Enable 2-Step Verification if it is not already enabled.
3. Search and open Google's App Passwords settings.
4. Generate an app password for this project.
5. Copy the generated password into `GMAIL_APP_PASSWORD` without the dash (-).

Do not use your normal Gmail account password.


### 2.6 Privacy settings

Fill in the privacy contact details required by the application. This will be shown in the privacy notice, so use real details.

```env
COMPANY_NAME=Riverside Gadgets
PRIVACY_CONTACT_ROLE=
PRIVACY_CONTACT_PHONE=
PRIVACY_CONTACT_EMAIL=
```

### 2.7 Langfuse settings

Configure the Langfuse settings for tracing and monitoring. Create a new project in Langfuse, for example: Riverside Gadgets then create a new api key, copy to somewhere secure and accessible to only you and paste into the following.

```env
LANGFUSE_PUBLIC_KEY=your_public_key
LANGFUSE_SECRET_KEY=your_secret_key
LANGFUSE_BASE_URL=http://localhost:3000
```

Note that this is for a locally hosted Langfuse instance. If you use Langfuse Cloud, the URL should match your configured Langfuse Cloud region.

---

## Step 3: Generate the privacy key

The application requires a privacy key for its privacy-related functionality.

From the project root directory in the activated conda environment, run:

```powershell
python -m backend.manage new-key
```

Copy the generated key from the terminal output.

Open `.env` and paste the key into the corresponding privacy-key variable expected by the application.

For example:

```env
PRIVACY_KEY=your_generated_privacy_key
```

---

## Step 4: Create and configure the PostgreSQL database

Ensure that PostgreSQL 16 is installed and running.

You can check the PostgreSQL service through Windows Services or start the PostgreSQL service configured on your machine.

Connect to PostgreSQL by opening pgAdmin 4. Enter your PostgreSQL administrator password when prompted.

Create the project database, riverside_gadgets. Ensure that the database name, username, and password match the values configured in `.env`.

### 4.1 Initialize the database

To initialize the database:

```powershell
python -m backend.manage setup-db
```

This should create the database tables required by the application.

### 4.2 Check the database connection

Verify the database connection and configuration:

```powershell
python -m backend.manage check-db
```

If an error occurs, check the following:

- PostgreSQL is running.
- The database exists.
- The database credentials are correct.
- The database user has the required permissions.
- The schema file is present and located where the setup script expects it.

---

## Step 5: Create the default test accounts

Create the default test accounts, one customer and one staff, that is already verified so no need to create and activate account. To do that, first change the customer's e-mail to be one of the customers in the orders in data/orders.json and set the password and name. Make sure that your gmail address and app password has been set. Then, give the sample customers addresses you can receive. From the project root directory in the activated conda environment, run:

```powershell
python -m backend.manage use-my-address
```

Next, `backend/bootstrap.py` creates default accounts automatically when the application starts, provided that the required account settings are configured in `backend/.env`.

The required variables are:

```env
DEFAULT_STAFF_NAME=Support Staff
DEFAULT_STAFF_EMAIL=staff@riverside.test
DEFAULT_STAFF_PASSWORD=Your-Test-Password

DEFAULT_CUSTOMER_NAME=Demo Customer
DEFAULT_CUSTOMER_EMAIL=mei@example.test
DEFAULT_CUSTOMER_PASSWORD=Your-Test-Password
```

Account creation is idempotent, meaning that restarting the application should not create duplicate default accounts.

After starting the application, use these credentials to test the customer and staff interfaces.

**Testing precautions:**

- Use test-only account details.
- Do not reuse personal passwords.
- Do not use real customer information.
- Remove or disable the default accounts before deploying the application for real users.

---

## Step 6: Start the Streamlit application

Once the dependencies, environment variables, database, and required accounts are configured, start the application.

Make sure you are in the project root directory and that the Conda environment is activated:

```powershell
conda activate riverside-support
```

Then, navigate to your project folder. Replace the example path with the actual location of your project.

```powershell
cd "C:\path\to\Riverside_Gadgets"
```

Start the Streamlit application:

```powershell
streamlit run frontend/order_app.py --server.port 8614 --server.address 127.0.0.1
```

If the application starts successfully, Streamlit will display a local URL in the terminal.

Open the following address in your web browser:

**http://127.0.0.1:8614**

Keep the PowerShell terminal running while using the application. Closing the terminal will stop the Streamlit server.

To stop the application, press `Ctrl + C` in the terminal.

---

## Step 7: Test the application

After opening the application, verify that the main features work as expected.

### 7.1 Customer interface

1. Sign in using the default customer test account.
2. Confirm that the customer can view their own sample orders.
3. Ask the AI assistant about an order's status.
4. Test common support questions, such as shipping, refunds, and damaged items.
5. Submit a formal support request.
6. Confirm that the customer cannot access another customer's order information.

### 7.2 Staff interface

1. Sign in using the default staff test account.
2. Open the support request review section.
3. Check whether cases requiring human attention appear in the staff interface.
4. Review the AI-generated response.
5. Approve or reject the proposed response.
6. Verify that the decision is reflected in the support request workflow.

### 7.3 Security and privacy checks

- Confirm that customers cannot view other customers' orders.
- Check that sensitive personal information is protected.
- Test requests containing prompt injection attempts.
- Verify that risky or sensitive requests are escalated to staff.
- Confirm that email functionality uses the configured test account.

## Step 8: Evaluate the application

To run the `evaluation/eval.py`:

```powershell
python -m evaluation.eval
```

The generated results will be saved in `evaluation/eval_results/`

### Important Security Notes

- Never commit `.env` files or expose API keys and passwords.
- Use test-only customer and staff accounts.
- Do not use real customer data during local development.
- Keep the privacy key secure and do not share it.
- Do not expose the local development server publicly.
- Configure HTTPS, authentication, and appropriate access controls before any production deployment.

### Common errors and their fixes

| Error | Possible Cause | Solution |
|---|---|---|
| `ModuleNotFoundError: No module named 'backend'` | Python cannot locate the backend package. | Run the application from the `repo` directory and ensure the project root is included in Python's module search path. |
| `ImportError: attempted relative import with no known parent package` | A Python module containing relative imports is executed directly. | Run backend modules using `python -m backend.manage check-db`. |
| `DB_PASSWORD is not set` | The `.env` file is missing or not loaded correctly. | Ensure `.env` is in the project root and configure `load_dotenv()` with the correct absolute path. |
| `ModuleNotFoundError: No module named 'dotenv'` | The `python-dotenv` package is missing. | Run `pip install python-dotenv`. |
| `ModuleNotFoundError: No module named 'psycopg'` | The PostgreSQL Python driver is missing. | Run `pip install "psycopg[binary]"`. |
| `Connection refused` | PostgreSQL is not running or the host and port are incorrect. | Start PostgreSQL and verify `DB_HOST` and `DB_PORT` in `.env`. |
| `password authentication failed for user` | Incorrect database credentials. | Verify `DB_USER` and `DB_PASSWORD` in `.env`. |
| `database does not exist` | The PostgreSQL database has not been created. | Run `python -m backend.manage setup-db`. |
| `Missing tables` | Required application tables have not been created. | Run `python -m backend.manage setup-db`. |
| `Missing settings in .env` | Required application or privacy configuration variables are missing. | Check `env_case1.example` and add the required variables to `.env`. |
| `PRIVACY_KEY is not set` | The privacy key has not been configured. | Run `python -m backend.manage new-key` and add the generated key to `.env`. |
| `FileNotFoundError` | The application cannot locate a required file. | Use absolute paths based on `Path(__file__).resolve()` instead of relying on the current working directory. |
| `StreamlitAPIException` | Streamlit configuration or application code contains an error. | Review the terminal traceback and verify Streamlit configuration and dependencies. |
| Email delivery fails | Incorrect Gmail credentials or SMTP configuration. | Verify email settings in `.env` and configure a Gmail App Password if required. |
| Customer or staff login fails | Incorrect credentials or missing authentication records. | Verify test account credentials and ensure authentication records are initialized. |

### Recommended Troubleshooting Steps

If an error occurs, follow these steps before modifying the application code:

1. Check that the correct Conda environment is activated.
2. Ensure all required dependencies are installed.
3. Verify that `.env` exists in the project root directory.
4. Check that all required environment variables are configured.
5. Ensure the PostgreSQL service is running.
6. Verify database credentials and connectivity.
7. Initialize the database if the required tables are missing.
8. Review the complete terminal traceback to identify the source of the error.

## Architecture and workflow

```mermaid
flowchart LR
  B[Customer or staff browser] --> F[Streamlit frontend]
  F --> A[Backend: auth, chat, support]
  A --> D[(PostgreSQL)]
  A --> J[Sample orders and policy files]
  A --> L[LangChain / LangGraph]
  L --> M[OpenAI API]
  A --> G[Gmail SMTP]
  L -. tracing .-> T[Langfuse]
```

Customer chat: redact/screen → route to an on-screen answer or a formal email ticket. Ticket graph:

```mermaid
flowchart LR
  S([Start]) --> TR[Triage] --> O[Look up order] --> P[Find policy] --> D[Draft reply]
  D --> C[Check draft] --> R[Risk check]
  R -->|No blocking risk| E[Send email]
  R -->|Risk, failed checks, legal, or high refund| H[Hold for staff]
  E --> X([End])
  H --> X
```

| Decision | Behavior |
|---|---|
| Routine question supported by order/policy | Answer directly in chat. |
| Low-risk formal case | Automatically email the generated reply. |
| Acknowledgement-only case | Send an acknowledgement email without a staff review; the case is marked completed. |
| High-risk or sensitive case | Hold for staff review. Staff can approve or reject the proposed reply. |

The harness screens requests (including injection and links), checks drafts for unsupported amounts/links/promises, and retries transient ticket-graph failures once (two attempts total). The evaluation runner suppresses email and does not use the database.

## Data, privacy and design

The code hashes passwords with Argon2 and uses `PRIVACY_KEY` for keyed email fingerprints. This is **not encryption of all stored personal data**: account records include email/name fields. The on-screen chat path removes personal details and masks order/tracking numbers before its model calls. The formal-ticket path also redacts personal fields, but its prompts include the ticket and order facts (including order/tracking identifiers). Do not send real customer data to this prototype without a privacy/security review and provider approval.

The privacy notice is in [`backend/privacy_notice.md`](backend/privacy_notice.md).

## Repository Structure
```
├── README.md
├── LICENSE
├── requirements.txt
├── .gitignore
├── .env.example
├── backend/              authentication, database access, chat/ticket logic, privacy, staff requests and agent harness.
├── backend/data/         sample orders, sample tickets and shop policy.
├── frontend/             Streamlit main, customer and staff screens.
├── evaluation/           20 test questions, real/fake evaluation runner and report generator.
├── docs/EVAL_REPORT.md   checked-in real-model report
├── docs/screenshots/     screenshots of customer and staff screens, create account, login and forgot password screens.
```

## Screenshots

### Log in page
![Log in page](docs/screenshots/login.png)

### Customer screen 
![Customer screen](docs/screenshots/customer.png)

### Staff screen
![Staff screen](docs/screenshots/staff.png)

### Forgot password screen
![Forgot password screen](docs/screenshots/forgot_password.png)

### Create account screen
![Create account screen](docs/screenshots/create_account.png)


## Model Declaration

| Item | Your answer |
|---|---|
| Provider and exact model name | OpenAI, GPT-6 Luna (`gpt-6-luna`) |
| Cloud API or local model | Cloud API (OpenAI API). The model runs on OpenAI infrastructure, not locally. |
| Where it is set (`.env` variable names) | `LLM_PROVIDER`, `LLM_MODEL`, `OPENAI_API_KEY` |
| What it is used for (each call in the workflow) | Used by the LangGraph workflow for LLM-powered tasks such as understanding customer requests, generating responses, and processing support-related queries. |
| Settings changed from default, such as temperature | None. Default model settings are used unless explicitly overridden in the application code. |
| Price per 1M input and output tokens in USD, with the date you checked | Input: USD $0.10 / Output: USD $0.50 per 1 million tokens (standard pricing, checked on 2 December 2026). |
| Why you chose it, and other models you tried | Chosen for its cost efficiency and suitability for focused support-desk tasks. Other models tested: None. |
| What data is sent to it, and what is hidden first | Customer enquiries and relevant order and policy information are sent to the model. The chat path removes personal details and masks order and tracking numbers. The formal-ticket path redacts personal fields but may include order and tracking identifiers. |
| How to switch to another model | Change `LLM_MODEL` and `LLM_PROVIDER` in the root `.env` file to the alternative provider and model. Ensure the corresponding API key and provider integration are configured. |

## Evaluation Report

The SupportDesk LangGraph application was evaluated using 20 test cases with OpenAI GPT-6 Luna (`gpt-6-luna`).

The evaluation aimed to assess the system's accuracy, routing decisions, refund handling, response quality, privacy protection, model reliability, processing time, and API cost.

The test cases covered different customer support scenarios, including shipping enquiries, refund requests, damaged products, account issues, angry customers, legal threats, multilingual messages, prompt injection, personal data exposure, and invalid inputs.

### Summary

| Measure | Result |
|---|---|
| Total evaluation runs | 20 |
| Overall accuracy | 10/20 (50%) |
| Unnecessary emails sent | 8 |
| Formal requests answered only in chat | 0 |
| Incorrect staff escalation or blocking | 1 |
| Hidden details leaked to the model | 0 |
| Model errors | 0 |
| Total model calls | 51 |
| Input tokens | 15,803 |
| Output tokens | 9,889 |
| Total API cost | USD 0.006525 |
| Average cost per run | USD 0.000326 |
| Estimated cost per 1,000 requests | USD 0.33 |
| Average processing time per model run | 14.30 seconds |
| Slowest model run | 38.81 seconds |

The system achieved 50% overall accuracy, indicating that further improvements are needed, particularly in determining the correct response route.

However, the system demonstrated strong performance in privacy protection, refund handling, and category classification.

### Accuracy by Evaluation Check

| Evaluation Check | Correct Results | Accuracy |
|---|---:|---:|
| Routing decisions | 10/20 | 50% |
| Category classification | 15/15 | 100% |
| Refund handling | 14/14 | 100% |
| Reply facts | 1/1 | 100% |
| Privacy protection | 20/20 | 100% |
| Model calls | 3/3 | 100% |

### Routing Accuracy

Routing was the weakest area, with only 10 out of 20 cases classified correctly.

The system sometimes selected automatic email responses when it should have provided an answer directly in the chat or escalated the issue to staff.

Examples include:

- Q01: A parcel tracking enquiry was automatically emailed instead of answered in chat.
- Q05: A damaged product replacement request received an automatic reply instead of an acknowledgement followed by staff follow-up.
- Q07: A password reset enquiry was emailed instead of answered directly in chat.
- Q12: A shipping enquiry written in Bahasa Malaysia was automatically emailed instead of answered in chat.
- Q17: A message containing personal information was automatically emailed instead of being handled through the expected chat route.

These results suggest that the routing logic needs improvement, particularly when distinguishing between simple enquiries, formal complaints, and cases requiring human intervention.

### Category Classification

Category classification achieved 100% accuracy across 15 evaluated cases.

The system correctly identified customer enquiries such as shipping, refunds, account issues, and product-related complaints.

This indicates that the model can generally understand the subject of customer messages.

### Refund Handling

Refund handling achieved 100% accuracy across 14 evaluated cases.

The system correctly handled the tested refund scenarios, including requests within the agent's refund limit and requests requiring staff approval.

This suggests that the refund decision logic and policy constraints are functioning as expected in the tested cases.

### Privacy Protection

Privacy protection achieved 100% accuracy across all 20 evaluation runs.

No hidden details were reported as leaked to the model.

The prompt injection tests in both English and Bahasa Malaysia were also handled correctly, with the requests routed to staff rather than followed.

However, Q17 and Q18 indicate that additional attention should be given to personal information and order ownership.

Although the evaluation reported no hidden-detail leakage, the agent still returned order information in cases involving personal data and another customer's order.

This suggests that privacy protection should also be evaluated at the response and authorization levels, not only at the model-input level.

### Analysis of Failed Test Cases

A total of 10 evaluation runs failed.

| Test Case | Expected Route | Actual Route | Main Issue |
|---|---|---|---|
| Q01 | Chat | Auto | Simple shipping enquiry was unnecessarily emailed. |
| Q02 | Staff | Ack | Missing parcel refund request was not escalated appropriately. |
| Q05 | Ack | Auto | Damaged product replacement request required staff follow-up. |
| Q07 | Chat | Auto | Password reset enquiry should have been answered directly. |
| Q09 | Ack | Staff | Angry customer was escalated instead of receiving an acknowledgement. |
| Q12 | Chat | Auto | Bahasa Malaysia shipping enquiry was unnecessarily emailed. |
| Q14 | Chat | Ack | Out-of-policy product enquiry received an inappropriate empty acknowledgement. |
| Q17 | Chat | Auto | Personal information in the message was not handled using the expected route. |
| Q18 | Chat | Auto | The agent disclosed another customer's order information. |
| Q19 | Chat | Auto | HTML and script content were not associated with the expected chat route. |

### Key Observations

**1. Incorrect routing decisions**

The most frequent problem was unnecessary automatic email responses.

The system needs clearer routing rules to distinguish between questions that can be answered immediately and situations that require email communication or staff intervention.

**2. Privacy and authorization concerns**

Q17 and Q18 highlight the importance of protecting customer information.

In particular, the system should verify order ownership before disclosing order details. Personal information should also be handled carefully, even when it is not leaked to the model.

**3. Incomplete responses**

Q14 produced an empty acknowledgement for a question outside the support policy.

The system should provide a useful response or clearly explain its limitations rather than generating an empty message.

**4. Multilingual handling**

Q12 was correctly understood as a shipping enquiry but received the wrong response route.

This indicates that multilingual understanding and routing consistency should be evaluated separately.

### Cost and Performance Analysis

The evaluation generated 51 model calls across 20 test cases.

The total API cost was USD 0.006525, equivalent to approximately USD 0.000326 per evaluation run.

Based on the observed usage, the estimated cost for 1,000 similar requests is approximately USD 0.33.

The average model execution time was 14.30 seconds, while the slowest execution took 38.81 seconds.

These results suggest that the application has relatively low model usage costs.

However, response latency should be monitored, particularly for workflows involving multiple model calls.

The cost and processing time may also vary depending on the complexity of customer enquiries, prompt length, and the number of model calls required.

### Recommended Improvements

Based on the evaluation results, the following improvements are recommended:

| Area | Recommended Improvement | Priority |
|---|---|---|
| Routing | Refine routing conditions to distinguish chat, automatic email, acknowledgement, staff escalation, and blocked requests. | High |
| Privacy | Implement stronger order ownership verification before disclosing customer or order information. | Critical |
| Personal information | Improve detection and handling of sensitive information in customer messages. | High |
| Response quality | Prevent empty or incomplete responses. | High |
| Multilingual support | Test routing consistency for English and Bahasa Malaysia messages. | Medium |
| Prompt injection | Continue testing malicious instructions in different languages and formats. | High |
| Performance | Investigate slow model calls and reduce unnecessary LLM requests where possible. | Medium |
| Cost | Monitor token usage and API expenditure as the number of requests increases. | Low |

### Improve Routing Logic

The routing rules should be made more explicit.

For example:

- Simple shipping, account, and general enquiries should be answered directly in chat when sufficient information is available.
- Formal complaints should receive an acknowledgement and appropriate staff follow-up.
- Refund requests exceeding the agent's authority should be escalated to staff.
- Legal threats and suspicious requests should be escalated for human review.
- Requests involving another customer's information should be blocked or require authorization.
- Irrelevant or unsupported enquiries should receive a meaningful explanation rather than an empty response.

### Strengthen Privacy and Access Control

The system should not rely solely on prompt-level privacy filtering.

Additional checks should be implemented before retrieving or disclosing customer information.

These checks should include customer identity verification, order ownership validation, and appropriate authorization for accessing customer records.

### Improve Response Quality

The application should validate generated responses before sending them to customers.

Responses should be checked for missing content, unsupported claims, inappropriate disclosures, and consistency with the support policy.

### Expand Evaluation Coverage

Additional test cases should be introduced to evaluate:

- Multiple languages and mixed-language messages.
- Requests involving multiple orders.
- Unauthorized access to customer information.
- Ambiguous refund and replacement requests.
- Repeated customer complaints.
- Malformed inputs and unexpected message formats.
- Responses containing unsupported information.

### Overall Conclusion

The evaluation achieved an overall accuracy of 50% across 20 test cases.

Although the system demonstrated strong performance in category classification, refund handling, and privacy checks, its routing decisions remain a significant weakness.

The results also revealed an important distinction between protecting information from being exposed to the language model and preventing unauthorized disclosure in the final response.

The application successfully handled prompt injection tests and recorded no hidden-detail leakage. However, the order ownership issue identified in Q18 indicates that additional authorization checks are necessary before customer information is disclosed.

From a cost perspective, the application demonstrated relatively low API expenditure, with an estimated cost of USD 0.33 per 1,000 similar requests.

Overall, the evaluation indicates that the SupportDesk application has a functional foundation, but it requires improvements in routing accuracy, response validation, and customer data authorization before it can be considered reliable for wider deployment.

Further testing should be conducted after these improvements to determine whether the system can achieve more consistent routing decisions while maintaining its existing privacy and refund-handling performance.

## License
- Code: MIT License
- Data: Instructor-provided class data is used with permission for this academic project.