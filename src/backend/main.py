"""
RA 1 Research Assistant One FastAPI server.
Run: uvicorn src.backend.main:app --reload
"""
from __future__ import annotations

import json
import logging
import uuid
from contextlib import asynccontextmanager
from typing import AsyncIterator, List

from fastapi import FastAPI, HTTPException, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from .config import get_settings
from .agents.orchestrator import Orchestrator
from .models.schemas import (
    ChatMessage, ChatRequest, ConstructPlanRequest,
    ExecutePlanRequest, OrchestratorState, SSEEvent,
)
from .pipeline import get_or_create_session, save_session
from .retrieval import get_vector_store

logger = logging.getLogger(__name__)
settings = get_settings()


# ── Startup / shutdown ────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Seed mock vector store with sample data on startup
    store = get_vector_store()
    await store.seed_sample_data()
    logger.info("RA 1 Research Assistant One started — vector store seeded")
    yield
    logger.info("RA 1 Research Assistant One shutting down")


# ── App factory ───────────────────────────────────────────────────────────────

app = FastAPI(
    title="RA 1 Research Assistant One",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_orchestrator = Orchestrator()


# ── PDF extraction helper ─────────────────────────────────────────────────────

def _extract_pdf_text(raw_bytes: bytes) -> str | None:
    """Try multiple PDF libraries in order. Return None if none are available."""
    import io

    # 1. PyMuPDF (fitz) — fastest, best quality
    try:
        import fitz  # type: ignore  # PyMuPDF

        doc = fitz.open(stream=raw_bytes, filetype="pdf")
        pages = []
        for page in doc:
            pages.append(page.get_text())
        doc.close()
        text = "\n\n".join(pages)
        if text.strip():
            return text
    except ImportError:
        pass
    except Exception as exc:
        logger.warning("PyMuPDF extraction failed: %s", exc)

    # 2. pdfplumber
    try:
        import pdfplumber  # type: ignore

        with pdfplumber.open(io.BytesIO(raw_bytes)) as pdf:
            text = "\n\n".join(page.extract_text() or "" for page in pdf.pages)
        if text.strip():
            return text
    except ImportError:
        pass
    except Exception as exc:
        logger.warning("pdfplumber extraction failed: %s", exc)

    # 3. PyPDF2 / pypdf
    try:
        from pypdf import PdfReader  # type: ignore

        reader = PdfReader(io.BytesIO(raw_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n\n".join(pages)
        if text.strip():
            return text
    except ImportError:
        pass
    except Exception as exc:
        logger.warning("pypdf extraction failed: %s", exc)

    return None


# ── SSE helper ────────────────────────────────────────────────────────────────

def _sse_line(event: SSEEvent) -> str:
    data = json.dumps(event.data, default=str)
    return f"event: {event.event}\ndata: {data}\n\n"


def _persist_assistant_turn(state: OrchestratorState, event: SSEEvent) -> None:
    if event.event != "done" or not state.final_answer.strip():
        return

    data = event.data if isinstance(event.data, dict) else {}
    assistant_msg = ChatMessage(
        role="assistant",
        content=state.final_answer,
        citations=data.get("citations", []),
        confidence=data.get("confidence"),
        show_plan_button=bool(data.get("show_plan_button", False)),
        intent_score=state.intent_score,
        metadata={
            "faq": data.get("faq", []),
            "plan_id": data.get("plan_id"),
            "web_search": state.web_search,
            "turn": state.turn,
        },
    )
    state.messages.append(assistant_msg)


# ── Routes ────────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"status": "ok", "version": "1.0.0"}


@app.post("/api/chat")
async def chat(req: ChatRequest):
    """
    Main chat endpoint — returns an SSE stream of events:
      intent, agent_activity, delta, plan, step_start, step_done, done, error
    """
    session_id = req.session_id or str(uuid.uuid4())
    state = get_or_create_session(session_id)

    state.active_agents = []
    state.final_answer = ""
    state.error = None

    # Apply user's source exclusions for this request
    state.excluded_sources = req.excluded_sources
    state.web_search = req.web_search

    # Bootstrap history only when the backend session is empty.
    if req.history and not state.messages:
        state.messages.extend(req.history)

    # Append incoming user message
    user_msg = ChatMessage(role="user", content=req.message)
    state.messages.append(user_msg)
    state.turn += 1

    # Re-attach plan if executing
    if req.execute_plan and req.approved_plan_id and not state.plan:
        raise HTTPException(status_code=400, detail="execute_plan=true but no plan in session")

    async def event_stream() -> AsyncIterator[str]:
        # Yield session id first
        yield _sse_line(SSEEvent(event="session", data={"session_id": session_id}))

        gen = _orchestrator._run(
            state,
            execute_plan=req.execute_plan,
            approved_plan_id=req.approved_plan_id,
        )
        async for event in gen:
            if event.event == "done":
                _persist_assistant_turn(state, event)
                save_session(state)
            elif event.event == "error":
                save_session(state)
            yield _sse_line(event)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/plan/construct")
async def construct_plan(req: ConstructPlanRequest):
    """Explicitly trigger the Planner Agent."""
    from .agents.planner_agent import PlannerAgent
    state = get_or_create_session(req.session_id)
    planner = PlannerAgent()
    state = await planner.run(state, goal=req.goal)
    save_session(state)
    if state.error:
        raise HTTPException(status_code=500, detail=state.error)
    return state.plan


@app.post("/api/plan/execute")
async def execute_plan(req: ExecutePlanRequest):
    """Execute a previously constructed plan via SSE stream."""
    state = get_or_create_session(req.session_id)
    state.plan = req.plan

    async def stream() -> AsyncIterator[str]:
        gen = _orchestrator._execute_plan_flow(state)
        async for event in gen:
            yield _sse_line(event)
        save_session(state)

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/session/{session_id}")
async def get_session_info(session_id: str):
    from .pipeline import get_session
    state = get_session(session_id)
    if not state:
        raise HTTPException(status_code=404, detail="Session not found")
    return {
        "session_id": state.session_id,
        "turn": state.turn,
        "message_count": len(state.messages),
        "has_plan": state.plan is not None,
        "intent": state.intent,
    }


@app.post("/api/documents/ingest")
async def ingest_documents(docs: list[dict]):
    """Ingest documents into the vector store."""
    from .models.schemas import DocumentChunk
    store = get_vector_store()
    chunks = [DocumentChunk(**d) for d in docs]
    await store.upsert(chunks)
    return {"ingested": len(chunks)}


@app.post("/api/documents/upload")
async def upload_document(file: UploadFile = File(...)):
    """Upload a text/markdown/pdf file — chunk it and ingest into the vector store."""
    from .models.schemas import DocumentChunk

    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided")

    allowed = {".txt", ".md", ".csv", ".json", ".py", ".js", ".ts", ".html", ".pdf"}
    ext = "." + file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: {ext}")

    raw_bytes = await file.read()

    # Basic text extraction
    if ext == ".pdf":
        text = _extract_pdf_text(raw_bytes)
        if text is None:
            raise HTTPException(
                status_code=400,
                detail="PDF extraction failed. Install PyMuPDF (pip install pymupdf) or pdfplumber (pip install pdfplumber).",
            )
    else:
        text = raw_bytes.decode("utf-8", errors="ignore")

    if not text.strip():
        raise HTTPException(status_code=400, detail="File appears to be empty")

    # Chunk the text (~500 char paragraphs with overlap)
    chunk_size = 500
    overlap = 80
    chunks: List[DocumentChunk] = []
    i = 0
    while i < len(text):
        end = min(i + chunk_size, len(text))
        snippet = text[i:end].strip()
        if snippet:
            chunks.append(DocumentChunk(
                content=snippet,
                source_title=file.filename,
                source_url=None,
                metadata={"uploaded": True, "chunk_index": len(chunks)},
            ))
        i += chunk_size - overlap

    if not chunks:
        raise HTTPException(status_code=400, detail="Could not extract any text chunks")

    store = get_vector_store()
    await store.upsert(chunks)

    return {
        "filename": file.filename,
        "chunks_ingested": len(chunks),
        "total_chars": len(text),
    }
