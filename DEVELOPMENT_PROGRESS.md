# EvidenceOS Development Progress (`DEVELOPMENT_PROGRESS.md`)

## Completed Milestones
- [x] Phase 0: Environment inspection, Git setup, architecture & tracking files.
- [x] Phase 1: Monorepo foundation, dual-dialect SQLAlchemy 2 ORM (`SQLite` + `PostgreSQL/pgvector`), Alembic config, `.gitignore`, `.env.example`, GitHub Actions CI.
- [x] Phase 2: Authentication (JWT + refresh token rotation + API keys + password reset + sessions) & Workspaces with RBAC (`owner`, `admin`, `editor`, `viewer`).
- [x] Phase 3: Document management (upload, validate, preview, collections, comments, bulk delete, versioning).
- [x] Phase 4: Ingestion pipeline (PDF, DOCX, TXT, MD, HTML; 4 chunking strategies: `fixed`, `recursive`, `paragraph`, `semantic`; embeddings; keywords; job tracking).
- [x] Phase 5: Hybrid search engine (BM25 + vector cosine similarity + Reciprocal Rank Fusion + reranker + history & suggestions).
- [x] Phase 6: Source-grounded AI Research Assistant (conversations, verified citations, page references, insufficient-evidence detection, Markdown export).
- [x] Phase 7: Knowledge graph (entity & co-occurrence relationship extraction, NetworkX degree centrality prominence scoring, interactive SVG explorer).
- [x] Phase 8: Real database-backed analytics dashboard with Recharts.
- [x] Phase 9: AI Evaluation Laboratory (`Precision@K`, `Recall@K`, `MRR`, `NDCG`, `Hit Rate`, `Faithfulness`, `Citation Precision`, `Answer Relevance`).
- [x] Phase 10: Collaboration (invitations, comments, shared collections, notifications, audit log/activity feed).
- [x] Phase 11: Security hardening (security headers, strict tenant isolation verified via pytest, threat model documented).
- [x] Phase 12: Next.js production build & TypeScript check passed; backend pytest suite passed (5/5).

## Test Results
- Backend (`pytest apps/api/tests -v`): **5 passed** (unit + full end-to-end API & cross-tenant isolation suite).
- Frontend (`cd apps/web && npm run build`): **Compiled successfully** with strict TypeScript checking.

## Key Engineering Decisions
- Added portable dual-dialect types (`GUID`, `JSONType`, `VectorList`) so EvidenceOS runs out of the box locally with zero Docker/paid APIs while preserving PostgreSQL + `pgvector` support.
- Fixed BM25 zero-IDF edge case on small 1–2 chunk corpora with a term-frequency fallback.
- Fixed async SQLAlchemy `MissingGreenlet` errors by refreshing updated ORM objects before serialization.
- Enforced strict `insufficient_evidence` detection when zero meaningful query terms overlap retrieved evidence sentences.
