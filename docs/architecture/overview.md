# EvidenceOS System Architecture Overview

> Turn documents into connected knowledge.

## High-Level Architecture

```mermaid
flowchart LR
    U[User Browser] --> W["Next.js Web App (apps/web)"]
    W -->|REST + JWT| A["FastAPI Backend (apps/api)"]
    A --> D[(SQLite dev / PostgreSQL + pgvector prod)]
    A --> I[Ingestion Pipeline]
    I --> E[Embedding Provider]
    I --> K[Knowledge Graph / NetworkX]
    A --> R[Hybrid Retrieval: BM25 + Vector + RRF]
    A --> L[LLM Provider: Local Extractive / Ollama]
    A --> V[Evaluation Lab: P@K, R@K, MRR, NDCG]
```

## Module Boundaries

- **API Layer (`apps/api/app/api/v1/`)**: Versioned REST routes (`auth`, `users`, `workspaces`, `documents`, `collections`, `search`, `conversations`, `knowledge-graph`, `analytics`, `evaluations`, `notifications`).
- **Authorization & Security (`apps/api/app/api/deps.py`, `app/core/security.py`)**: Bearer JWT access tokens, refresh token rotation, SHA-256 hashed API keys, bcrypt password hashing, sliding-window rate limiting, and strict workspace RBAC (`owner > admin > editor > viewer`).
- **Database Layer (`apps/api/app/db/`, `app/models/`)**: Dual-dialect SQLAlchemy 2 async ORM supporting zero-Docker SQLite (`aiosqlite`) locally and PostgreSQL + `pgvector` in production.
- **Services (`apps/api/app/services/`)**:
  - `ingestion.py` — PDF, DOCX, TXT, Markdown, HTML extraction, normalization, 4 chunking strategies (`fixed`, `recursive`, `paragraph`, `semantic`), keyword extraction, idempotent job tracking.
  - `providers.py` — Configurable embedding (`local`, `ollama`, optional `sentence-transformers`) and LLM (`local` extractive citation-verified synthesizer, `ollama`) abstractions.
  - `retrieval.py` — BM25 keyword search (with small-corpus positive-IDF floor), cosine similarity vector search, Reciprocal Rank Fusion (RRF), and token-coverage reranking.
  - `knowledge_graph.py` — Deterministic entity & co-occurrence relationship extraction with NetworkX degree centrality prominence scoring.
  - `evaluation.py` — Deterministic IR metrics (`Precision@K`, `Recall@K`, `MRR`, `NDCG`, `Hit Rate`) and explicitly labeled heuristic groundedness metrics (`answer_relevance`, `citation_precision`, `faithfulness`).
- **Frontend (`apps/web/`)**: Next.js 14 App Router, TypeScript strict mode, Tailwind CSS dark-first charcoal/indigo design system, Recharts analytics, interactive SVG knowledge graph.
