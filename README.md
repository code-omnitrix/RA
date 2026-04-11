# RA 1 Research Assistant One

A production-grade multi-agent research pipeline with a streaming Next.js frontend. Decomposes complex research queries into structured execution plans, routes work across specialised agents, validates every input and output through a three-layer guardrail stack, and streams results back to the UI over Server-Sent Events.

---

## Table of Contents

- [Architecture](#architecture)
- [Agent Roles](#agent-roles)
- [Guardrail System](#guardrail-system)
- [Tools](#tools)
- [Retrieval Pipeline](#retrieval-pipeline)
- [Setup Instructions](#setup-instructions)
- [Environment Reference](#environment-reference)
- [Running Tests](#running-tests)
- [Observability](#observability)
- [Provider Compatibility](#provider-compatibility)

---

## Architecture

### High-Level Flow

```mermaid
flowchart TD
    Browser(["Browser — Next.js"])
    API["FastAPI\nCORS · session hydration · SSE StreamingResponse"]
    IG["Input Guardrails — Layer 1\ninjection · harm · domain · PII"]
    ORC["Orchestrator\nintent classify · route to agent mode"]
    RA["Retrieval Agent\ndirect Q&A / research"]
    PL["Planner Agent\ngoal → ExecutionPlan DAG 3–8 steps"]
    EX["Executor Agent\nruns each step · calls tools"]
    CR["Critic Agent\nquality check · contradiction detect"]
    OG["Output Guardrails — Layer 2\ncitation check · confidence · toxicity"]
    BG["Behavioral Guardrails — Layer 3\nloop cap · rate limit · audit log"]

    Browser -->|"POST /chat"| API
    API --> IG
    IG -->|pass| ORC
    IG -->|block| Browser
    ORC -->|"SIMPLE / RESEARCH"| RA
    ORC -->|"PLAN_REQUIRED"| PL
    ORC -->|"EXECUTION"| EX
    PL --> EX
    EX --> CR
    RA --> OG
    CR --> OG
    OG --> BG
    BG -->|"SSE stream"| Browser
```

### Component Map

```mermaid
flowchart LR
    subgraph BE["src/backend"]
        main["main.py\nFastAPI · routes · lifespan"]
        config["config.py\nPydantic-settings"]

        subgraph agents["agents/"]
            orch["orchestrator.py"]
            plan["planner_agent.py"]
            exec["executor_agent.py"]
            crit["critic_agent.py"]
            ret["retrieval_agent.py"]
            base["base_agent.py"]
        end

        subgraph guards["guardrails/"]
            ing["input_guards.py — L1"]
            outg["output_guards.py — L2"]
            beg["behavioral_guards.py — L3"]
        end

        subgraph models["models/"]
            llm["llm_client.py"]
            sch["schemas.py"]
        end

        subgraph pipeline["pipeline/"]
            sess["session_manager.py"]
        end

        subgraph retrieval["retrieval/"]
            emb["embedder.py"]
            retr["retriever.py"]
            vs["vector_store.py"]
        end

        subgraph tools["tools/"]
            ws["web_search.py"]
            calc["calculator.py"]
            ce["code_executor.py"]
            bt["base_tool.py"]
        end
    end

    subgraph FE["src/frontend/src"]
        subgraph app["app/"]
            layout["layout.tsx"]
            page["page.tsx"]
        end

        subgraph comp["components/"]
            ci["ChatInput"]
            cm["ChatMessage"]
            aap["AgentActivityPanel"]
            pv["PlanView"]
            cfm["ConfidenceMeter"]
            cc["CitationCard"]
            rp["RightPanel"]
            sb["Sidebar"]
        end

        lib["lib/api.ts"]
        store["store/chatStore.ts"]
        types["types/index.ts"]
    end

    main --> agents
    main --> guards
    main --> pipeline
    main --> retrieval
    orch --> plan & exec & crit & ret
    retr --> emb & vs
    exec --> tools
    page --> comp
    page --> lib
    lib --> store
```

---

## Agent Roles

| Agent | Trigger | Responsibility |
|---|---|---|
| **Orchestrator** | Every request | Classifies intent (QUERY / RESEARCH / PLAN_REQUIRED / EXECUTION), selects agent mode, gates with guardrails, streams SSE events |
| **Planner** | `PLAN_REQUIRED` intent | Converts goal into a dependency-aware DAG of 3–8 steps; each step carries tool list, estimated minutes, and success criteria |
| **Executor** | Each plan step | Carries out a single step by calling one or more tools; returns structured `ToolResult` |
| **Critic** | After executor | Scores output quality, flags contradictions with prior retrieved chunks, optionally requests a retry |
| **Retrieval Agent** | SIMPLE / RESEARCH mode | Direct embed → search → rerank path, bypassing the full plan loop |

### Intent Classification

The Orchestrator classifies intent using lightweight keyword regexes before spending any LLM tokens:

| Intent | Example trigger | Route |
|---|---|---|
| `QUERY` | "What is RAG?" | Retrieval Agent → direct answer |
| `RESEARCH` | "Compare transformer vs LSTM" | Retrieval Agent + web search |
| `PLAN_REQUIRED` | "Build me a research pipeline" | Planner → Executor → Critic |
| `EXECUTION` | "Execute" (after viewing a plan) | Executor runs saved plan |

---

## Guardrail System

Guardrails form three independent layers. A `BLOCK` result from any check terminates the request and returns a user-facing error. A `WARN` result annotates the response but does not stop it.

### Layer 1 — Input Guardrails (`input_guards.py`)

Applied **before** any token reaches the LLM. Four checks run in sequence:

| Check | Method | Block condition |
|---|---|---|
| **Prompt injection** | 10 regex patterns covering `ignore previous instructions`, `jailbreak`, `DAN mode`, XML system-tag override, etc. | Any pattern matches |
| **Harm classifier** | 4 regex patterns covering drug/weapon synthesis, explicit harm, CSAM, and cyberattack tooling | Any pattern matches |
| **Domain restriction** | Keyword overlap against `allowed_topics` from config; generic research verbs always pass | Score below `domain_similarity_threshold` (default 0.35) with no overlap → WARN only |
| **PII scanner** | Regexes for SSN, credit card (Visa/MC/Amex/Discover), email, and phone number | Detected PII → WARN + redaction advisory |

### Layer 2 — Output Guardrails (`output_guards.py`)

Applied **after** the LLM responds, before the answer streams to the client:

| Check | Method | Action |
|---|---|---|
| **Citation validator** | Counts declarative sentences vs supplied `Citation` objects. Coverage < 30 % → WARN | Disclaimer appended to response |
| **Confidence scorer** | Averages `similarity` across all citations. Thresholds: High ≥ 0.80, Medium ≥ 0.55, Low < 0.55 | Confidence badge set on `ChatMessage` |
| **Output toxicity** | 2 regex patterns for self-harm direction and violent language directed at humans | Response blocked entirely |

### Layer 3 — Behavioral Guardrails (`behavioral_guards.py`)

Applied **around every agent iteration**:

| Check | Method | Action |
|---|---|---|
| **Loop sanity** | Compares `iteration_count` against `max_agent_iterations` (default 12) | Loop terminated; partial result returned |
| **Rate limiter** | In-memory per-user RPM counter with 60 s sliding window. Limit: `rate_limit_rpm` (default 60) | Request queued; user notified |
| **Tool call budget** | Per-session cumulative tool call counter. Limit: `rate_limit_tool_calls_per_session` (default 100) | Tool usage throttled |
| **Audit logger** | Appends JSON line to `data/audit.jsonl` for every event | Persistent append-only log |

> **Production note:** The rate limiter uses an in-memory `defaultdict`. Replace with Redis for multi-process deployments. The audit log JSONL can be shipped directly to Langfuse or Arize Phoenix.

---

## Tools

| Tool | Key | Description |
|---|---|---|
| **Web Search** | `web_search` | Tavily async search. Falls back to mock results when `TAVILY_API_KEY` is absent. |
| **Calculator** | `calculator` | AST-walking safe evaluator — no `eval`/`exec`. Supports `+−×÷^%`, `sqrt`, `log`, `sin/cos/tan`, `factorial`, and named constants (`pi`, `e`). |
| **Code Executor** | `code_executor` | Runs Python snippets in a sandboxed subprocess with stdout/stderr capture and a configurable timeout. |
| **Retrieval** | `retrieval` | Not a standalone tool — invoked via `RetrievalAgent`; listed in plan steps as a tool name. |

---

## Retrieval Pipeline

```mermaid
flowchart TD
    Q(["User query"])
    E["Embedder\nembed query → float[1024]"]
    V["Vector Store\nANN search top_k=8"]
    R["Reranker\n0.7 × vector_score + 0.3 × keyword_overlap\n→ top 4"]
    C["Citation Mapper\nscore → ConfidenceLevel\n→ List[Citation]"]

    Q --> E --> V --> R --> C
```

**Embedding providers:** VoyageAI (`voyage-3`, 1024-dim) · OpenAI · mock (deterministic random, good for CI)

**Vector store backends:** Pinecone · Weaviate · mock (in-memory, sample data seeded on startup)

The reranker is a lightweight keyword-overlap fusion. Swap with Cohere Rerank or a cross-encoder for production quality.

---

## Setup Instructions

### Prerequisites

- Python 3.11+
- Node.js 18+ and npm 9+
- An [OpenRouter](https://openrouter.ai/keys) API key **or** `LLM_PROVIDER=mock` to run fully offline

### 1. Clone and configure environment

```bash
git clone <repo-url>
cd RA

# Copy the example config
cp .env.example .env
```

Open `.env` and set at minimum:

```dotenv
LLM_API_KEY=sk-or-v1-<your-openrouter-key>
LLM_MODEL=anthropic/claude-3.5-sonnet   # or any model slug on your provider
```

To run **completely offline / without any API keys**, set:

```dotenv
LLM_PROVIDER=mock
```

### 2. Backend

```bash
# Create and activate a virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Start the API server (reload on save)
uvicorn src.backend.main:app --reload --port 8000
```

The API is now live at `http://localhost:8000`. Interactive docs: `http://localhost:8000/docs`.

### 3. Frontend

```bash
cd src/frontend
npm install
npm run dev       # development server with hot reload
```

Open `http://localhost:3000`.

For a production build:

```bash
npm run build
npm start
```

### 4. Optional integrations

#### Real web search (Tavily)

```dotenv
TAVILY_API_KEY=tvly-<your-key>    # https://tavily.com
WEB_SEARCH_ENABLED=true
```

#### Pinecone vector store

```dotenv
VECTOR_DB_PROVIDER=pinecone
PINECONE_API_KEY=<your-key>
# PINECONE_INDEX defaults to "aria-research" — rename to match your index
```

#### VoyageAI embeddings

```dotenv
EMBEDDING_PROVIDER=voyage
VOYAGE_API_KEY=<your-key>
EMBEDDING_MODEL=voyage-3
```

#### Alternate LLM providers

Any OpenAI-compatible endpoint works. Examples:

```dotenv
# LM Studio (local)
LLM_API_BASE=http://localhost:1234/v1
LLM_API_KEY=not-needed
LLM_MODEL=@cf/meta/llama-3.1-8b-instruct

# Ollama
LLM_API_BASE=http://localhost:11434/v1
LLM_API_KEY=ollama
LLM_MODEL=llama3.1
```

---

## Environment Reference

| Variable | Default | Description |
|---|---|---|
| `LLM_API_KEY` | `""` | API key for your LLM provider |
| `LLM_API_BASE` | `https://openrouter.ai/api/v1` | Base URL of the OpenAI-compatible endpoint |
| `LLM_MODEL` | `anthropic/claude-3.5-sonnet` | Model slug passed to the API |
| `LLM_PROVIDER` | `openai` | `openai` for any real provider · `mock` for offline use |
| `LLM_TEMPERATURE` | `0.2` | Sampling temperature |
| `LLM_MAX_TOKENS` | `4096` | Max tokens per completion |
| `VECTOR_DB_PROVIDER` | `mock` | `pinecone` · `weaviate` · `mock` |
| `EMBEDDING_PROVIDER` | `mock` | `voyage` · `openai` · `mock` |
| `TAVILY_API_KEY` | `""` | Optional. Web search disabled if absent |
| `WEB_SEARCH_ENABLED` | `true` | Master switch for web search tool |
| `MAX_AGENT_ITERATIONS` | `12` | Hard cap on agent loop iterations |
| `RATE_LIMIT_RPM` | `60` | Per-user requests per minute |
| `HARM_THRESHOLD` | `0.75` | Input harm score above which requests are blocked |
| `CONFIDENCE_HIGH` | `0.80` | Citation similarity threshold for HIGH confidence |
| `CONFIDENCE_MEDIUM` | `0.55` | Citation similarity threshold for MEDIUM confidence |
| `RETRIEVAL_TOP_K` | `8` | Candidates fetched from vector store |
| `RERANK_TOP_K` | `4` | Top documents kept after reranking |
| `AUDIT_LOG_PATH` | `data/audit.jsonl` | Append-only audit log path |
| `LANGFUSE_PUBLIC_KEY` | `""` | Optional Langfuse observability |
| `DEBUG` | `false` | Enable FastAPI debug mode |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed CORS origins |

---

## Running Tests

```bash
# From repo root
pip install pytest pytest-asyncio
pytest evaluation/ -v
```

The test suite in `evaluation/test_aria.py` covers:
- Orchestrator intent classification
- Guardrail blocking and pass cases
- Planner plan structure validation
- Retrieval + citation pipeline
- Tool correctness (calculator, web search mock)

---

## Observability

Every guardrail event, agent iteration, tool call, and response is written to `data/audit.jsonl` in JSONL format:

```jsonc
{
  "ts": "2026-04-11T12:00:00.000000",
  "session_id": "abc-123",
  "user_id": "user-456",
  "event": "input_guardrail_pass",
  "payload": { ... }
}
```

For production tracing, set `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` to ship traces to [Langfuse](https://langfuse.com). The audit log schema is compatible with Arize Phoenix as well.

---

## Provider Compatibility

| Capability | Free / local | Paid cloud |
|---|---|---|
| LLM | `LLM_PROVIDER=mock` or Ollama/LM Studio | OpenRouter, OpenAI, Anthropic, Google |
| Embeddings | `EMBEDDING_PROVIDER=mock` | VoyageAI `voyage-3`, OpenAI `text-embedding-3` |
| Vector store | `VECTOR_DB_PROVIDER=mock` (in-memory) | Pinecone, Weaviate |
| Web search | Mock results (3 placeholder hits) | Tavily |

All mock providers produce deterministic outputs suitable for local development and CI — no network calls are made.
