# RA 1 — Architecture Reference

Detailed diagrams for the internal structure of the system. For a high-level overview see [README.md](README.md).

---

## Component Map

Full module dependency graph across the backend and frontend.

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

## Retrieval Pipeline

How a user query is turned into a ranked, cited list of source documents.

```mermaid
flowchart TD
    Q(["User query"])
    E["Embedder\nembed query → float[1024]"]
    V["Vector Store\nANN search top_k=8"]
    R["Reranker\n0.7 × vector_score + 0.3 × keyword_overlap\n→ top 4"]
    C["Citation Mapper\nscore → ConfidenceLevel\n→ List[Citation]"]

    Q --> E --> V --> R --> C
```

| Stage | Implementation | Provider options |
|---|---|---|
| **Embedder** | `retrieval/embedder.py` | VoyageAI `voyage-3` (1024-dim) · OpenAI · mock |
| **Vector Store** | `retrieval/vector_store.py` | Pinecone · Weaviate · mock (in-memory, seeded on startup) |
| **Reranker** | `retrieval/retriever.py` | Keyword-overlap fusion (default) · drop-in for Cohere Rerank / cross-encoder |
| **Citation Mapper** | `retrieval/retriever.py` | Maps similarity score → `ConfidenceLevel` (HIGH ≥ 0.80, MEDIUM ≥ 0.55, LOW < 0.55) |
