# 🔒 CyberChange Manager

A full-stack **Cybersecurity Change Management** application built with **FastAPI** (Python) and a clean vanilla-JS frontend. It implements a complete CAB (Change Advisory Board) approval workflow with AI-powered risk analysis via the Anthropic Claude API.

---

## Features

| Feature | Details |
|---|---|
| **User Management** | Admin, Change Requester, and CAB Member roles with department assignment |
| **Change Request Lifecycle** | Draft → Pending Approval → Approved/Rejected → Implemented |
| **CAB Approval Workflow** | Multi-member review; all must approve; any rejection immediately rejects |
| **Audit Trail** | Every action on every change is immutably logged with user and timestamp |
| **AI Analysis** | Claude analyses descriptions and suggests Standard vs Emergency classification + risk flags |
| **Email Notifications** | SMTP-based notifications for submissions, decisions, and periodic reminders |
| **Reminder Scheduler** | Emergency changes: remind every 5 h · Standard changes: remind every 5 days |
| **Dashboard** | Live stats, activity feed, and per-user pending approval counter |
| **REST API** | Full OpenAPI docs at `/api/docs` |

---

## Tech Stack

- **Backend:** Python 3.10+, FastAPI, SQLAlchemy 2, SQLite
- **Auth:** JWT (python-jose) + bcrypt (passlib)
- **AI:** Anthropic Claude API (`anthropic` SDK)
- **Email:** Python `smtplib` (STARTTLS / SSL)
- **Scheduler:** APScheduler (background thread)
- **Frontend:** Vanilla HTML/CSS/JavaScript (no framework, served by FastAPI)

---

## Prerequisites

- Python **3.10** or newer
- `pip` (comes with Python)
- An **Anthropic API key** (optional — AI falls back to keyword analysis without it)
- An **SMTP server** (optional — set `EMAIL_ENABLED=false` to disable email)

---

## Quick Start

### 1. Clone / Download

```bash
git clone <repo-url> change-management
cd change-management
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment

```bash
cp .env.example .env
```

Open `.env` and fill in your values:

```env
# Minimum required — everything else has safe defaults
SECRET_KEY=replace-with-a-long-random-string

# Optional: AI analysis (falls back to keyword mode if omitted)
ANTHROPIC_API_KEY=sk-ant-api03-...

# Optional: Email (set EMAIL_ENABLED=false to skip during development)
EMAIL_ENABLED=false
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=you@gmail.com
SMTP_PASSWORD=your-app-password
SMTP_FROM=you@gmail.com
```

### 5. Start the server

```bash
cd backend
python main.py
```

The server starts at **http://localhost:8000**.

> **Alternatively**, use uvicorn directly from the project root:
> ```bash
> uvicorn backend.main:app --reload --port 8000
> ```

### 6. Open the app

Navigate to **http://localhost:8000** in your browser.

---

## Default Login

| Field | Value |
|---|---|
| Email | `admin@changeman.local` |
| Password | `Admin@123456` |

The admin account is created automatically on first run.  
**Change this password in `.env` (`ADMIN_PASSWORD`) before deploying to any shared environment.**

---

## User Roles

| Role | Capabilities |
|---|---|
| **Admin** | Full access — manage users, view/edit all changes, act as CAB reviewer |
| **Change Requester** | Create and submit change requests, view own changes |
| **CAB Member** | Review assigned change requests, approve or reject with mandatory reason |

---

## Workflow Guide

1. **Admin** creates CAB Member and Change Requester accounts in *User Management*
2. **Change Requester** creates a change request (*New Change*), optionally runs AI analysis, assigns CAB members, then clicks **Submit for Approval**
3. All assigned **CAB Members** receive an email and see the change in *My Approvals*
4. Each CAB member votes — rejection requires a reason; all must approve for the change to be approved
5. The requester is notified by email with the final decision
6. Once work is done, the requester marks the change as **Implemented**

---

## API Documentation

Interactive Swagger UI is available at:

```
http://localhost:8000/api/docs
```

ReDoc is at:

```
http://localhost:8000/api/redoc
```

---

## Email Configuration

### Gmail (recommended for testing)

1. Enable **2-Factor Authentication** on your Google account
2. Go to **Google Account → Security → App Passwords**
3. Create an app password for "Mail"
4. Use that 16-character password as `SMTP_PASSWORD` in `.env`

```env
EMAIL_ENABLED=true
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USERNAME=you@gmail.com
SMTP_PASSWORD=xxxx-xxxx-xxxx-xxxx
SMTP_FROM=you@gmail.com
SMTP_TLS=true
```

### Disable email (local dev)

```env
EMAIL_ENABLED=false
```

Emails are logged to the console instead of being sent.

---

## Project Structure

```
change-management/
├── backend/
│   ├── main.py              # FastAPI app, startup, static file serving
│   ├── database.py          # SQLAlchemy engine and session factory
│   ├── models.py            # ORM models (User, ChangeRequest, Approval, AuditLog…)
│   ├── schemas.py           # Pydantic request/response schemas
│   ├── auth.py              # JWT creation, password hashing, FastAPI dependencies
│   ├── routers/
│   │   ├── users.py         # User CRUD endpoints
│   │   ├── changes.py       # Change request lifecycle endpoints
│   │   ├── approvals.py     # CAB voting endpoints
│   │   └── dashboard.py     # Stats, activity feed, CAB status
│   └── services/
│       ├── email_service.py # SMTP email with HTML templates
│       ├── ai_service.py    # Anthropic Claude integration
│       └── scheduler.py     # APScheduler background reminder job
├── frontend/
│   ├── index.html           # Single-page application shell
│   ├── css/style.css        # Dark cybersecurity theme
│   └── js/app.js            # All frontend logic (vanilla JS)
├── .env.example             # Environment variable template
├── requirements.txt         # Python dependencies
└── README.md
```

---

## Database

SQLite is used by default. The database file `change_management.db` is created automatically in the `backend/` directory on first run.

To use a different database (e.g., PostgreSQL), change the `DATABASE_URL` in `.env`:

```env
DATABASE_URL=postgresql://user:password@localhost/cyberchange
```

> You will also need to `pip install psycopg2-binary` for PostgreSQL.

---

## Security Notes

- JWT tokens expire after **8 hours** (configurable in `auth.py`)
- Passwords are hashed with **bcrypt** (cost factor 12)
- `SECRET_KEY` must be a long random string in production — generate one with:
  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```
- CORS is set to `allow_origins=["*"]` for development — restrict this in production
- The default admin hint on the login page should be removed before deployment

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `ModuleNotFoundError` | Make sure your virtualenv is activated and `pip install -r requirements.txt` was run |
| Port 8000 already in use | Change the port: `uvicorn backend.main:app --port 8001` |
| AI analysis returns mock results | Check `ANTHROPIC_API_KEY` is set correctly in `.env` |
| Email not sending | Set `EMAIL_ENABLED=false` to test without email, then verify SMTP credentials |
| `check_same_thread` error | This is a SQLite threading warning — already suppressed in `database.py` |
| Frontend not loading | Make sure you're running from the `backend/` directory so the relative path to `frontend/` resolves correctly |
