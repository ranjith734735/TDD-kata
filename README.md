# Event Ticket Booking System

A full-stack event ticket booking application built for the Incubyte Software Craftsperson apprenticeship assessment. The backend uses FastAPI, SQLAlchemy and SQLite; the frontend uses React, Vite and Tailwind CSS.

## Features

- User registration and JWT-based login.
- Admin-only event creation, editing, deletion and seat additions.
- Upcoming event listing and search by name, venue, category, date range and price range.
- Ticket booking with integer validation, availability checks and prevention of past-event bookings.
- Booking history and owner-only cancellation.
- Ticket price snapshot stored at booking time.
- Conditional database updates to reduce the risk of overselling and duplicate seat restoration.

## Technology

Python 3.11+, FastAPI, Pydantic, SQLAlchemy 2.x, SQLite, python-jose, Passlib, React 18, Vite, Tailwind CSS and Pytest.

## Project structure

```text
.
├── app/                 # FastAPI application, models, security, admin bootstrap
├── frontend/            # React + Vite + Tailwind UI
├── prompts/             # Original AI conversation exports required by assessment
├── tests/               # Pytest API tests
├── requirements.txt
└── render.yaml           # Single-service Render deployment
```

## Deploy one website (Render)

The production React build is served by the FastAPI application. The browser uses same-origin `/api` requests, so the frontend and API share one Render web service and one public URL.

1. In Render, choose **New → Blueprint** and connect this repository.
2. Select the `main` branch and deploy the Blueprint defined by `render.yaml`.
3. Enter a unique `ADMIN_EMAIL` and a strong `ADMIN_PASSWORD` (at least 12 characters) when Render requests the unsynced environment variables. Render generates `SECRET_KEY`.
4. Wait for the first deployment to finish. In the service Shell, run `python -m app.create_admin` once to create the administrator.
5. Open the `onrender.com` URL shown in the Render dashboard. The same URL serves the React website and the FastAPI API; API documentation is at `/docs`.

The Blueprint uses a paid Starter web service with a 1 GB persistent disk because SQLite must survive restarts and deployments. Do not change this to a free instance while keeping SQLite for real bookings: free services do not support persistent disks, and their filesystem is ephemeral. Free web services also spin down after 15 minutes without traffic. See [Render web services](https://render.com/docs/web-services), [persistent disks](https://render.com/docs/disks), and [free instance limitations](https://render.com/docs/free).

Every push to `main` triggers a new deployment. The database file is stored at `/var/data/events.db` on the persistent disk.

## Run locally (Windows PowerShell)

### Backend

From the repository root:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Create the first admin account with a unique password of at least 12 characters:

```powershell
$env:ADMIN_NAME="Event Admin"
$env:ADMIN_EMAIL="admin@example.com"
$env:ADMIN_PASSWORD="replace-with-a-long-unique-password"
python -m app.create_admin
```

Set a strong JWT secret and start the API:

```powershell
$env:SECRET_KEY="replace-with-a-long-random-secret"
uvicorn app.main:app --reload
```

API: http://127.0.0.1:8000  
Interactive API docs: http://127.0.0.1:8000/docs

SQLite creates `events.db` in the repository root on first run.

### Frontend

Open a second terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Open the Vite URL shown in the terminal (normally http://localhost:5173).

### Tests

From the repository root with the virtual environment active:

```powershell
pytest -q
```

Tests use an isolated in-memory SQLite database. Record the real command output in the submission; do not report a passing test until it has actually run.

## API overview

| Method | Endpoint | Access |
|---|---|---|
| POST | `/api/auth/register` | Public |
| POST | `/api/auth/login` | Public |
| GET | `/api/events` | Public |
| GET | `/api/events/search` | Public |
| POST | `/api/events` | Admin |
| PUT | `/api/events/{id}` | Admin |
| DELETE | `/api/events/{id}` | Admin |
| POST | `/api/events/{id}/add-seats` | Admin |
| POST | `/api/events/{id}/book` | Authenticated user |
| GET | `/api/bookings/me` | Authenticated user |
| POST | `/api/bookings/{id}/cancel` | Booking owner |

Authenticated requests use `Authorization: Bearer <access_token>`.

Search accepts optional parameters: `name`, `venue`, `category`, `from_date`, `to_date`, `min_price`, and `max_price`.

## Business rules

- Event codes are unique; duplicates return HTTP 409.
- Ticket quantities must be strict positive integers.
- Booking cannot exceed available seats or happen after an event starts.
- Each successful booking stores the user, event, quantity, total price, timestamp and status.
- Total price is calculated using the ticket price at booking time.
- Only the booking owner may cancel, only before the event starts, and only once.
- Cancellation restores the booked seats.
- Admin-only endpoints reject regular users.

## Test report

Run `pytest -q` and paste the actual output here before submission. Include the date, Python version and test count. This repository includes automated API tests, but does not claim a passing result until the suite has been executed in the target environment.

## Screenshots

Add genuine screenshots of the running application under `docs/screenshots/` and embed them here before submission.

## My AI Usage

I used ChatGPT as an AI development assistant during this assessment to help break down requirements, discuss API and database structure, draft business-rule tests, scaffold parts of the FastAPI backend and React interface, and review edge cases such as overselling and repeated cancellation.

I am responsible for reviewing, running, debugging and understanding the submitted code. I will validate suggestions against the assessment requirements and official documentation and be prepared to explain the implementation and trade-offs during an interview.

I also used [list any other AI tools actually used, such as Gemini, and describe the specific work done with each]. Keep the complete, original AI conversation exports in `prompts/` as required. Do not submit summaries in place of original exports.

## Known limitations / next improvements

- Add pagination and richer search controls.
- Add event detail pages and end-to-end browser tests.
- Add coverage reporting and CI test artifacts.
- Consider migrating SQLite to managed PostgreSQL as usage grows.
- Add a production-ready admin provisioning and account recovery workflow.
