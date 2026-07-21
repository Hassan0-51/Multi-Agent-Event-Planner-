import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, RedirectResponse

from database.database import init_db
from api.routes import api_app
from services.google_auth import build_auth_url, exchange_code, is_authenticated


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Smart Meeting Planner",
    description="Multi-agent AI meeting planner with LangGraph, FastAPI, and Google Gemini",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/api", api_app)


@app.get("/")
async def root():
    return {
        "message": "Smart Meeting Planner API",
        "version": "1.0.0",
        "docs": "/docs",
        "frontend": "Run 'streamlit run frontend/streamlit_app.py' to start the UI",
    }


@app.get("/health")
async def health():
    return {"status": "healthy", "google_connected": is_authenticated()}


@app.get("/oauth2callback")
async def oauth2callback(request: Request):
    code = request.query_params.get("code")
    state = request.query_params.get("state")
    if not code:
        return HTMLResponse(
            "<h3>Authorization failed: no code received.</h3>"
            "<p><a href='/api/google/connect'>Try again</a></p>",
            status_code=400,
        )
    try:
        exchange_code(code, state=state)
        return HTMLResponse(
            "<h3>Google account connected successfully!</h3>"
            "<p>You can close this tab and return to the Meeting Planner.</p>"
            "<p><a href='http://localhost:8501'>Open Streamlit UI</a></p>"
        )
    except Exception as exc:
        return HTMLResponse(
            f"<h3>Authorization failed:</h3><p>{exc}</p>"
            "<p><a href='/api/google/connect'>Start Google login again</a></p>",
            status_code=500,
        )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)