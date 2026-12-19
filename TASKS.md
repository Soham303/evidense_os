# EvidenceOS Task Checklist (`TASKS.md`)

## Phase 0: Discovery and Planning
- [x] Inspect existing environment and runtime capabilities (`node`, `python3`, `git`).
- [x] Initialize Git repository and configure remote.
- [x] Create project tracking files (`TASKS.md`, `DEVELOPMENT_PROGRESS.md`, `ENGINEERING_BACKLOG.md`).
- [ ] Define system architecture and database schema specifications.

## Phase 1: Repository Foundation and Infrastructure
- [ ] Create monorepo directory structure (`apps/web`, `apps/api`, `packages/ui`, `packages/shared-types`, `services/*`, `infrastructure/*`).
- [ ] Initialize Python backend environment (`poetry` or `pip` / virtualenv, FastAPI, SQLAlchemy, Alembic, Pydantic).
- [ ] Initialize Next.js frontend project with TypeScript, Tailwind CSS, shadcn/ui setup, and React Flow.
- [ ] Create Docker Compose configuration for PostgreSQL (`pgvector`), Redis, and local services.
- [ ] Set up testing frameworks (`pytest` for Python, `vitest`/`playwright` for frontend).

## Phase 2: Authentication and Workspaces
- [ ] Database models for Users, Sessions, Workspaces, Workspace Members, Invitations, and Audit Logs.
- [ ] Backend API: JWT Authentication, password hashing, registration, login, refresh token rotation, logout.
- [ ] Backend API: Workspace CRUD, member management, RBAC (Owner, Admin, Editor, Viewer).
- [ ] Frontend: Authentication pages (Login, Registration, Password Reset) and Workspace dashboard layout.

## Phase 3: Document Management
- [ ] Database models for Documents, Document Versions, Collections, Tags, and Processing Status.
- [ ] Backend API: Document upload (PDF, DOCX, TXT, Markdown, HTML), validation, metadata extraction, and storage.
- [ ] Backend API: Collections and tag management, bulk operations.
- [ ] Frontend: Document library, upload dropzone, document preview, and collection views.

## Phase 4: Document Ingestion Pipeline
- [ ] Asynchronous background workers (Celery + Redis) for document processing.
- [ ] Text extraction service for PDF, DOCX, TXT, Markdown, HTML.
- [ ] Chunking strategies (Fixed-size, Recursive, Paragraph-aware, Semantic) with page reference preservation.
- [ ] Embedding generation service (Sentence Transformers) and vector storage with `pgvector`.
- [ ] Keyword indexing (BM25) and ingestion status tracking / failure recovery.

## Phase 5: Hybrid Search Engine
- [ ] Backend retrieval engine combining vector search (`pgvector`) and keyword search (BM25/PostgreSQL full-text).
- [ ] Hybrid result fusion (RRF / weighted scoring) and reranking integration.
- [ ] Search API endpoints with advanced filters (tags, dates, collections, workspaces).
- [ ] Frontend: Search explorer interface with filters, history, and suggestions.

## Phase 6: AI Research Assistant
- [ ] RAG conversation models (Conversations, Messages, Citations).
- [ ] Retrieval pipeline integration (Query processing, hybrid retrieval, reranking, context construction).
- [ ] LLM integration (Ollama / configurable providers) with streaming responses and citation validation.
- [ ] Frontend: Conversational research assistant interface with source citations, page references, and evidence excerpts.

## Phase 7: Knowledge Graph
- [ ] Entity and relationship extraction service (using NLP/LLM + NetworkX).
- [ ] Database models for Entities, Relationships, and Document-Entity links.
- [ ] Knowledge Graph API endpoints.
- [ ] Frontend: Interactive graph visualization using React Flow, entity details panel, and graph filtering.

## Phase 8: Analytics
- [ ] Database-backed analytics service (document counts, chunk stats, search/assistant usage, performance metrics).
- [ ] Analytics API endpoints.
- [ ] Frontend: Recharts-powered analytics dashboard with usage over time and collection statistics.

## Phase 9: AI Evaluation Laboratory
- [ ] Evaluation models (Datasets, Question-Answer pairs, Expected sources, Experiment runs).
- [ ] Evaluation runner for metrics (Precision@K, Recall@K, MRR, NDCG, Answer Relevance, Faithfulness, Citation Precision).
- [ ] Frontend: Evaluation laboratory UI, experiment creation, comparison dashboards, and history.

## Phase 10: Collaboration
- [ ] Real-time workspace invitations, comments on documents/excerpts, and shared collections.
- [ ] Notification system and activity feeds.
- [ ] Frontend: Notifications panel, comment threads, and activity stream.

## Phase 11: Security and Optimization
- [ ] Security audit: rate limiting, SQL injection defense, XSS protection, tenant isolation verification, and input validation.
- [ ] Threat model documentation (`docs/security/threat-model.md`).
- [ ] Performance optimizations (indexing, caching, query tuning).

## Phase 12: Full Integration and Finalization
- [ ] End-to-end testing (Playwright) across key user journeys.
- [ ] Final code review passes (functional, engineering, product quality).
- [ ] Comprehensive documentation (`README.md`, architecture guides, API docs).
- [ ] Final release preparation and CHANGELOG update.
