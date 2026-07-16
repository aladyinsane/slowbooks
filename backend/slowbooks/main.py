"""FastAPI application entry point.

Run with:  uvicorn slowbooks.main:app --reload
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from slowbooks.api.routes import router

app = FastAPI(
    title="SlowBooks",
    description="Simple accounting software that doesn't suck to use.",
    version="0.1.0",
)

# The Vite dev server runs on a different port, so the browser treats it as a
# different origin. Localhost only -- there is no remote anything (ADR 0001).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/")
def root():
    return {"name": "SlowBooks", "version": "0.1.0", "docs": "/docs"}
