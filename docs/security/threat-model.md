# EvidenceOS Threat Model

## Assets & Trust Boundaries

1. **User Credentials & Sessions**: Passwords hashed with `bcrypt` (cost 12); refresh tokens and API keys stored strictly as SHA-256 hashes; refresh tokens rotate on every use and old tokens are immediately revoked.
2. **Multi-Tenant Workspace Data**: Every document, chunk, collection, conversation, entity, search history record, analytics aggregate, and evaluation dataset is scoped by `workspace_id`. `require_workspace_member()` enforces server-side membership and hierarchical RBAC (`viewer`, `editor`, `admin`, `owner`) on every request.
3. **File Upload Safety**: Strict extension allowlist (`pdf`, `docx`, `txt`, `md`, `html`, `htm`), sanitized basenames (prevents path traversal), configurable upload size limit (`MAX_UPLOAD_SIZE`), and SHA-256 content hashing.
4. **LLM / RAG Grounding**: Citation indices strictly correspond to retrieved chunk objects; the local extractive provider explicitly returns `insufficient_evidence=true` when zero meaningful query terms match retrieved sentences.
5. **Transport & Browser Headers**: Middleware sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Referrer-Policy: strict-origin-when-cross-origin`.

## Verified Security Controls

- Cross-workspace tenant isolation is explicitly tested in `apps/api/tests/test_api_integration.py` (User B receives HTTP `403` across workspaces, documents, search, conversations, knowledge graph, analytics, and evaluations).
- Refresh token reuse after rotation is explicitly tested and rejected with HTTP `401`.
- Audit trail records registration, login, logout, password resets, profile changes, API key creation/revocation, workspace mutations, invitations, and document uploads/deletions.
