# Smart Meeting Planner

Smart Meeting Planner is a full-stack AI assistant for planning and managing meetings from a single natural-language request. It uses FastAPI for the backend, Streamlit for the frontend, LangGraph for workflow orchestration, Google Gemini for language understanding, and Google Calendar/Gmail for calendar events and email invitations.

## What the project does

- Accepts a natural-language meeting request such as “Schedule a meeting with Ali tomorrow at 3 PM”.
- Extracts meeting details like title, participants, date, time, duration, location, and agenda.
- Stores meetings in a local SQLite database.
- Creates Google Calendar events and sends invitations through Gmail.
- Supports uploading a document and optionally including its summary or attachment in the email.
- Uses a human approval step before execution so actions can be reviewed before sending emails or creating calendar events.

## Main features

- Multi-agent workflow using LangGraph
- FastAPI REST API backend
- Streamlit web UI
- Google Gemini-based planning and summarization
- SQLite persistence for meetings and participant preferences
- Google OAuth integration for Gmail and Calendar
- Approval-based execution for calendar/email actions

## Project structure

```text
meeting-planner/
├── app.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── agents/
│   ├── approval_agent.py
│   ├── calendar_agent.py
│   ├── db_agent.py
│   ├── email_agent.py
│   ├── planner_agent.py
│   └── supervisor_agent.py
├── api/
│   └── routes.py
├── credentials/
├── database/
│   ├── database.py
│   └── models.py
├── frontend/
│   └── streamlit_app.py
├── graph/
│   ├── state.py
│   └── workflow.py
├── services/
│   ├── calendar_service.py
│   ├── email_service.py
│   └── google_auth.py
├── uploads/
├── utils/
│   └── gemini.py
└── scripts/
    └── start_frontend.ps1
```

### Folder overview

- app.py: Starts the FastAPI backend server.
- agents/: Contains the individual AI agents that process intent, planning, calendar, email, approval, and database tasks.
- api/: Contains the FastAPI route definitions for meetings and Google OAuth.
- database/: Holds the SQLite models and database logic.
- frontend/: Contains the Streamlit UI.
- graph/: Stores the workflow state and orchestration logic.
- services/: Contains calendar, email, and Google authentication services.
- uploads/: Stores sample uploaded files for testing.
- utils/: Contains the Gemini client wrapper.

## Tech stack

- Python 3.10+
- FastAPI
- Streamlit
- LangGraph
- Google Gemini API
- Google APIs for Gmail and Calendar
- SQLAlchemy
- python-dotenv

## Requirements

- Python 3.10 or newer
- A Google account
- A Google Gemini API key
- Google Cloud project with Gmail and Calendar APIs enabled

## Local setup

### 1. Clone the project

```bash
git clone <your-repo-url>
cd meeting-planner
```

### 2. Create a virtual environment

On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Create your environment file

Copy the example environment file and edit it:

```powershell
Copy-Item .env.example .env
```

Then open .env and fill in the values.

## Getting a Gemini API key

1. Open Google AI Studio: https://aistudio.google.com/app/apikey
2. Sign in with your Google account.
3. Click “Create API key”.
4. Copy the generated key.
5. Paste it into your .env file as:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

> If you experience access errors, make sure your Google account has access to Gemini and that the API key has permission to use the model.

## Getting Google OAuth credentials for Gmail and Calendar

These steps are required for the Google login flow used by the app.

### 1. Create or select a Google Cloud project

1. Open https://console.cloud.google.com/
2. Create a new project or select an existing one.
3. Give the project a name such as “Meeting Planner App”.

### 2. Enable required APIs

In the Google Cloud Console:

- Go to APIs & Services -> Library
- Search and enable:
  - Gmail API
  - Google Calendar API

### 3. Configure the OAuth consent screen

1. Go to APIs & Services -> OAuth consent screen
2. Choose External for local development
3. Fill in the app information
4. Add your support email
5. Save and continue until the screen is complete

### 4. Add test users

This is very important for local development.

1. Open the OAuth consent screen
2. Go to Test users
3. Add the Google account you will use to sign in, for example:
   - yourname@gmail.com
4. Save the test user

If you do not add your Gmail account here, the Google sign-in flow may fail during local testing.

### 5. Create an OAuth client ID

1. Go to APIs & Services -> Credentials
2. Click Create Credentials -> OAuth client ID
3. Choose Web application
4. Add the redirect URI:

```text
http://localhost:8000/oauth2callback
```

5. Click Create
6. Copy the Client ID and Client Secret

### 6. Put the credentials in .env

Add the values to your .env file:

```env
GMAIL_CLIENT_ID=your_google_client_id_here
GMAIL_CLIENT_SECRET=your_google_client_secret_here
GMAIL_REDIRECT_URI=http://localhost:8000/oauth2callback
```

You can also use the optional aliases that the app supports:

```env
GOOGLE_CALENDAR_CLIENT_ID=your_google_client_id_here
GOOGLE_CALENDAR_CLIENT_SECRET=your_google_client_secret_here
GOOGLE_CALENDAR_REDIRECT_URI=http://localhost:8000/oauth2callback
```

## Optional: Gmail SMTP fallback

If you want to use Gmail SMTP as a fallback for sending emails, you can also set:

```env
GMAIL_USER=your_gmail_address_here
GMAIL_APP_PASSWORD=your_google_app_password_here
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
```

To generate a Gmail app password:

1. Open your Google Account
2. Go to Security
3. Enable 2-Step Verification
4. Create an App Password
5. Use that value in GMAIL_APP_PASSWORD

## Multi-agent architecture

The app uses a layered multi-agent workflow where each agent handles a specific part of the meeting lifecycle.

```mermaid
flowchart TD
    A[User Request<br/>Streamlit UI] --> B[Supervisor Agent]
    B --> C[Planner Agent]
    B --> D[Context Agent]
    B --> E[Memory Agent]
    C --> F[Validation Agent]
    D --> G[Document Agent]
    E --> H[Database Agent]
    F --> I[Calendar Agent]
    F --> J[Email Agent]
    H --> K[Approval Agent]
    I --> K
    J --> K
    K --> L[Execution Agent]
    L --> M[Database History Update]
    L --> N[Google Calendar / Gmail]

    subgraph "Core Flow"
        B
        C
        D
        E
        F
        H
        K
        L
    end
```

### Agent responsibilities

- Supervisor Agent: analyzes the request and routes the workflow.
- Planner Agent: turns the user message into a structured meeting plan.
- Context Agent: extracts relevant meeting details such as title, participants, date, and time.
- Memory Agent: checks stored participant preferences and improves meeting timing suggestions.
- Validation Agent: ensures the core meeting data is complete before execution.
- Document Agent: reads uploaded documents and creates summaries or attachments.
- Database Agent: saves and updates meeting records.
- Calendar Agent: prepares the calendar event payload.
- Email Agent: prepares professional email invitations.
- Approval Agent: pauses the workflow for human review before sending emails or creating calendar events.
- Execution Agent: performs the actual calendar/event actions and sends emails.

## Running the app

### Start the API server

```bash
python app.py
```

The API will be available at:

- http://localhost:8000/docs for Swagger UI
- http://localhost:8000/api/google/connect for Google connection setup

### Start the Streamlit UI

In a new terminal:

```bash
streamlit run frontend/streamlit_app.py
```

Then open:

- http://localhost:8501

## How to use the app

1. Open the Streamlit UI.
2. Create a new meeting request in natural language.
3. Optionally upload a document.
4. Review the generated plan.
5. Approve the meeting if required.
6. The app will create a calendar event and/or send an email invitation if Google credentials are configured.

## GitHub upload checklist

To make this project ready for GitHub, keep the local environment file private and do not commit secrets.

```bash
git init
git branch -M main
git add .
git commit -m "Initial project setup"
git remote add origin https://github.com/<your-username>/<your-repo-name>.git
git push -u origin main
```

## Suggested repository name

A good GitHub repository name is:

```text
smart-meeting-planner
```

## Recommended terminal commands

Run these in PowerShell from the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

In another terminal:

```powershell
streamlit run frontend/streamlit_app.py
```

## Notes

- The app stores data locally in SQLite, so no external database server is required.
- Google authentication is required for full calendar/email functionality.
- If Google sign-in fails, verify that your Gmail account is listed under OAuth consent screen test users and that the redirect URI is exactly http://localhost:8000/oauth2callback.
