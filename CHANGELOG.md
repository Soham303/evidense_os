# Changelog

All notable changes to EvidenceOS will be documented in this file.

## [0.1.0] - 2026-12-19
- Complete initial release of EvidenceOS monorepo (`apps/api`, `apps/web`).
- Implemented JWT authentication with refresh-token rotation, API keys, sessions, password reset, and multi-tenant workspaces with RBAC.
- Implemented document management and ingestion pipeline supporting PDF, DOCX, TXT, Markdown, and HTML with 4 chunking strategies (`fixed`, `recursive`, `paragraph`, `semantic`).
- Implemented hybrid search combining BM25, vector cosine similarity, Reciprocal Rank Fusion (RRF), and reranking.
- Implemented source-grounded RAG research assistant with verified page-level citations, insufficient-evidence detection, and Markdown export.
- Implemented knowledge graph extraction with NetworkX prominence scoring and interactive visualization.
- Implemented real DB-backed analytics dashboard, AI Evaluation Laboratory (`Precision@K`, `Recall@K`, `MRR`, `NDCG`, `Hit Rate`, `Faithfulness`, `Citation Precision`), collaboration features, and audit logging.
- Added automated pytest unit/integration test suite (including cross-workspace tenant isolation verification), GitHub Actions CI workflow, architecture overview, and threat model documentation.
