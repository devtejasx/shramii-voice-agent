"""Starts the public demo on Vercel. It is the same graph and the same page as on the laptop. Only two things are different:
there are no databases, and the two model calls go to online/reader.py because the 7B model does not fit on a free web host."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.update(ONLINE_DEMO="1", USE_DATABASES="0", LANGSMITH_TRACING="false")      # before voice_agent is imported

from fastapi import Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

from online import reader  # noqa: E402
from voice_agent import detail, rag  # noqa: E402
from voice_agent.web import app  # noqa: E402,F401

detail.ask_model = reader.read_reply
rag.answer_question = reader.answer_question


@app.middleware("http")
async def refuse_large_requests(request: Request, call_next):
    if int(request.headers.get("content-length") or 0) > 60_000:
        return JSONResponse({"detail": "The request is too large."}, status_code=413)
    return await call_next(request)
