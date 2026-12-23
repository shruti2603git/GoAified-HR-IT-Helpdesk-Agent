"""FastAPI entrypoint for the GoAified HR/IT Helpdesk Agent."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.agent import helpdesk_graph, run_helpdesk_agent
from app.config import get_settings
from app.db import check_db_health, get_db_connection
from app.mcp_client import list_mcp_tools
from app.rag import ingest_policies
from app.voice import synthesize_speech_base64, synthesize_speech_bytes, transcribe_audio

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Auto-index HR/IT policy docs into pgvector on first startup (idempotent)."""
    try:
        result = ingest_policies(force=False)
        logger.info("Startup RAG check: %s", result)
    except Exception as exc:
        logger.warning("Startup policy ingestion skipped/failed (Postgres may not be ready yet): %s", exc)
    logger.info("GoAified UI: http://localhost:3000 (Docker) | API Docs: http://localhost:8000/docs")
    yield


settings = get_settings()
app = FastAPI(
    title="GoAified HR/IT Helpdesk Agent API",
    version="1.0.0",
    description="LangGraph agent with pgvector RAG, FastMCP Postgres tools, 3-layer guardrails, and free Voice STT/TTS.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------
# Schemas
# ------------------------------------------------------------------
class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class TtsRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=3000)


# ------------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------------
@app.get("/api/health")
async def health():
    db_status = check_db_health()
    return {
        "status": "ok" if db_status.get("status") == "ok" else "degraded",
        "llm_provider": settings.llm_provider,
        "llm_model": settings.llm_model,
        "llm_configured": settings.has_llm_key,
        "stt_model": settings.stt_model,
        "tts_voice": settings.tts_voice,
        "embedding_model": settings.embedding_model,
        "database": db_status,
    }


@app.post("/api/chat")
async def chat(req: ChatRequest):
    return await run_helpdesk_agent(req.message, channel="text")


@app.post("/api/voice")
async def voice_chat(audio: UploadFile = File(...)):
    """Voice endpoint: STT (Groq Whisper) -> SAME LangGraph agent & guardrails -> TTS (edge-tts)."""
    raw = await audio.read()
    max_bytes = settings.max_audio_mb * 1024 * 1024
    if not raw:
        raise HTTPException(status_code=400, detail="Empty audio upload.")
    if len(raw) > max_bytes:
        raise HTTPException(status_code=413, detail=f"Audio exceeds {settings.max_audio_mb} MB limit.")

    try:
        transcript = await transcribe_audio(
            raw,
            filename=audio.filename or "recording.webm",
            content_type=audio.content_type or "audio/webm",
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Speech-to-text failed: {exc}") from exc

    if not transcript:
        raise HTTPException(status_code=400, detail="Could not hear any speech in the recording. Please try again.")

    # Exact same guarded LangGraph pipeline as /api/chat!
    result = await run_helpdesk_agent(transcript, channel="voice")

    audio_b64 = ""
    try:
        audio_b64 = await synthesize_speech_base64(result["answer"])
    except Exception as exc:
        logger.warning("TTS synthesis failed (returning text only): %s", exc)

    return {
        "transcript": transcript,
        "audio_base64": audio_b64,
        "audio_mime": "audio/mpeg",
        **result,
    }


@app.post("/api/tts")
async def tts_endpoint(req: TtsRequest):
    """Synthesize MP3 speech for any assistant message on demand."""
    try:
        audio_bytes = await synthesize_speech_bytes(req.text)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TTS failed: {exc}") from exc
    return Response(content=audio_bytes, media_type="audio/mpeg")


@app.get("/api/tickets")
async def list_tickets():
    """Return recent tickets directly from Postgres for the UI Tickets tab."""
    try:
        with get_db_connection(readonly=True) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT ticket_id, employee_id, category, priority, title, description, status, created_at
                FROM tickets
                ORDER BY created_at DESC
                LIMIT 50;
                """
            )
            rows = cur.fetchall()
        return {"tickets": rows}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/mcp/tools")
async def mcp_tools():
    """Expose discovered tools from the FastMCP Postgres server."""
    try:
        tools = await list_mcp_tools()
        return {"tools": tools}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/graph")
async def graph_mermaid():
    """Return the Mermaid representation of the compiled LangGraph agent."""
    try:
        mermaid = helpdesk_graph.get_graph().draw_mermaid()
    except Exception:
        mermaid = ""
    return {"mermaid": mermaid}


@app.post("/api/ingest")
async def trigger_ingest(force: bool = False):
    """Manually (re)index docs/ into pgvector."""
    try:
        return ingest_policies(force=force)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
