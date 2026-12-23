"""Free Voice Pipeline: STT (Groq Whisper Free Tier) + TTS (edge-tts, zero API key).

Audio is transcribed to text, routed through the EXACT same ``run_helpdesk_agent()``
LangGraph pipeline (identical guardrails!), and synthesized back to natural MP3 speech.
"""

from __future__ import annotations

import base64
import io
import re

import edge_tts
import httpx

from app.config import get_settings


async def transcribe_audio(audio_bytes: bytes, filename: str = "audio.webm", content_type: str = "audio/webm") -> str:
    """Transcribe spoken audio using Groq Whisper (OpenAI-compatible /audio/transcriptions)."""
    settings = get_settings()
    api_key = settings.effective_stt_api_key
    if not api_key or "your_" in api_key.lower():
        raise RuntimeError(
            "STT_API_KEY / LLM_API_KEY is not configured. Add a free Groq API key in .env "
            "to enable Whisper speech-to-text."
        )

    url = f"{settings.stt_base_url.rstrip('/')}/audio/transcriptions"
    headers = {"Authorization": f"Bearer {api_key}"}
    files = {"file": (filename, io.BytesIO(audio_bytes), content_type)}
    data = {
        "model": settings.stt_model,
        "response_format": "json",
        "language": "en",
        "prompt": (
            "GoAified HR and IT helpdesk: leave days, annual leave, sick leave, casual leave, "
            "E101, E102, E105, WireGuard VPN, MFA, stipend, onboarding, ticket."
        ),
    }

    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, headers=headers, files=files, data=data)
        if resp.status_code >= 400:
            raise RuntimeError(f"STT failed ({resp.status_code}): {resp.text[:300]}")
        payload = resp.json()

    return (payload.get("text") or "").strip()


def _clean_for_speech(text: str) -> str:
    """Strip markdown formatting and bracket citations lightly so TTS sounds natural."""
    # Convert [leave_policy.md — Section] into concise spoken phrase
    cleaned = re.sub(r"\[([a-z0-9_]+\.md)\s*[—-]\s*([^\]]+)\]", r" (source: \1, \2)", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"\*\*(.*?)\*\*", r"\1", cleaned)
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"^[#>*\-]+\s*", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip()


async def synthesize_speech_bytes(text: str) -> bytes:
    """Synthesize MP3 audio via free Microsoft Neural voices (edge-tts, no API key)."""
    settings = get_settings()
    spoken = _clean_for_speech(text)
    if not spoken:
        return b""

    communicator = edge_tts.Communicate(
        text=spoken,
        voice=settings.tts_voice,
        rate=settings.tts_rate,
    )
    chunks: list[bytes] = []
    async for chunk in communicator.stream():
        if chunk.get("type") == "audio" and chunk.get("data"):
            chunks.append(chunk["data"])
    return b"".join(chunks)


async def synthesize_speech_base64(text: str) -> str:
    audio = await synthesize_speech_bytes(text)
    return base64.b64encode(audio).decode("ascii") if audio else ""
