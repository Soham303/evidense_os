import io
import os
import sys
import tempfile

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

# Configure isolated temporary SQLite database and upload directory for tests
_tmp_dir = tempfile.mkdtemp(prefix="evidenceos_test_")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{os.path.join(_tmp_dir, 'test.db')}"
os.environ["UPLOAD_DIR"] = os.path.join(_tmp_dir, "uploads")
os.environ["SECRET_KEY"] = "test-secret-key-for-evidenceos-pytest-suite"
os.environ["DEBUG"] = "true"

from app.db.session import close_db, init_db  # noqa: E402
from main import app  # noqa: E402


@pytest_asyncio.fixture(scope="module")
async def client():
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    await close_db()


@pytest.mark.asyncio
async def test_health(client: AsyncClient):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "healthy"


@pytest.mark.asyncio
async def test_full_platform_workflow_and_tenant_isolation(client: AsyncClient):
    # 1. Register User A
    reg_a = await client.post("/api/v1/auth/register", json={
        "email": "alice@evidenceos.dev",
        "password": "StrongPassword123!",
        "full_name": "Alice Researcher",
    })
    assert reg_a.status_code == 201, reg_a.text
    data_a = reg_a.json()
    headers_a = {"Authorization": f"Bearer {data_a['access_token']}"}
    refresh_a = data_a["refresh_token"]

    # Duplicate email should return 409
    dup = await client.post("/api/v1/auth/register", json={
        "email": "alice@evidenceos.dev",
        "password": "AnotherPassword123!",
        "full_name": "Alice Clone",
    })
    assert dup.status_code == 409

    # Refresh token rotation
    ref_res = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_a})
    assert ref_res.status_code == 200
    new_headers_a = {"Authorization": f"Bearer {ref_res.json()['access_token']}"}
    # Old refresh token must be revoked
    old_ref = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_a})
    assert old_ref.status_code == 401
    headers_a = new_headers_a

    # 2. List auto-provisioned workspace
    ws_list = await client.get("/api/v1/workspaces", headers=headers_a)
    assert ws_list.status_code == 200
    ws_id = ws_list.json()[0]["id"]

    # 3. Create API key and authenticate with it
    key_res = await client.post("/api/v1/users/me/api-keys", headers=headers_a, json={"name": "CI Key"})
    assert key_res.status_code == 201
    api_key = key_res.json()["secret_key"]
    me_via_key = await client.get("/api/v1/users/me", headers={"X-API-Key": api_key})
    assert me_via_key.status_code == 200
    assert me_via_key.json()["email"] == "alice@evidenceos.dev"

    # 4. Upload a Markdown research document (triggers extraction, chunking, embedding, indexing, knowledge graph)
    md_content = (
        "# Hybrid Retrieval Architecture\n\n"
        "EvidenceOS combines BM25 keyword retrieval with dense vector search using Reciprocal Rank Fusion. "
        "The ingestion pipeline extracts text from PDF, DOCX, TXT, Markdown, and HTML files while preserving page references.\n\n"
        "Researchers at Stanford University and DeepMind Labs study Retrieval Augmented Generation to ground Large Language Models "
        "with verifiable source citations. PostgreSQL with pgvector stores embeddings alongside relational metadata.\n\n"
        "When evaluating RAG systems, Precision@K, Recall@K, MRR, and NDCG measure deterministic retrieval quality, "
        "while faithfulness and citation precision assess answer grounding.\n"
    ).encode("utf-8")
    upload = await client.post(
        "/api/v1/documents/upload",
        headers=headers_a,
        data={
            "workspace_id": ws_id,
            "title": "Hybrid Retrieval Architecture",
            "tags": "rag,retrieval,bm25",
            "chunking_strategy": "recursive",
            "chunk_size": "500",
            "chunk_overlap": "80",
        },
        files={"file": ("hybrid_rag.md", io.BytesIO(md_content), "text/markdown")},
    )
    assert upload.status_code == 201, upload.text
    doc = upload.json()
    doc_id = doc["id"]
    assert doc["status"] == "completed"
    assert doc["chunk_count"] >= 1
    assert doc["entity_count"] >= 1

    # Chunks endpoint
    chunks_res = await client.get(f"/api/v1/documents/{doc_id}/chunks", headers=headers_a)
    assert chunks_res.status_code == 200
    assert len(chunks_res.json()) == doc["chunk_count"]

    # Add comment
    comment_res = await client.post(
        f"/api/v1/documents/{doc_id}/comments",
        headers=headers_a,
        json={"content": "Strong explanation of RRF fusion.", "page_number": 1},
    )
    assert comment_res.status_code == 201

    # Collections CRUD
    col_res = await client.post(
        "/api/v1/collections",
        headers=headers_a,
        json={"workspace_id": ws_id, "name": "RAG Papers", "color": "#8b5cf6"},
    )
    assert col_res.status_code == 201
    col_id = col_res.json()["id"]
    add_doc = await client.post(
        f"/api/v1/collections/{col_id}/documents",
        headers=headers_a,
        json={"document_id": doc_id},
    )
    assert add_doc.status_code == 201

    # 5. Hybrid Search (keyword, semantic, hybrid)
    for mode in ("keyword", "semantic", "hybrid"):
        s_res = await client.post("/api/v1/search", headers=headers_a, json={
            "workspace_id": ws_id,
            "query": "Reciprocal Rank Fusion BM25",
            "mode": mode,
            "top_k": 5,
        })
        assert s_res.status_code == 200, s_res.text
        body = s_res.json()
        assert body["total"] >= 1
        assert body["results"][0]["document_id"] == doc_id

    # Search history
    hist = await client.get(f"/api/v1/search/history?workspace_id={ws_id}", headers=headers_a)
    assert hist.status_code == 200
    assert len(hist.json()) >= 3

    # 6. RAG Research Assistant
    conv_res = await client.post("/api/v1/conversations", headers=headers_a, json={
        "workspace_id": ws_id,
        "scope": "workspace",
    })
    assert conv_res.status_code == 201
    conv_id = conv_res.json()["id"]

    ask = await client.post(f"/api/v1/conversations/{conv_id}/messages", headers=headers_a, json={
        "question": "How does EvidenceOS combine BM25 and vector search?",
        "top_k": 4,
    })
    assert ask.status_code == 200, ask.text
    assistant_msg = ask.json()["assistant_message"]
    assert len(assistant_msg["citations"]) >= 1
    assert "[1]" in assistant_msg["content"]
    assert assistant_msg["grounded"] is True

    # Insufficient evidence check
    ask_unknown = await client.post(f"/api/v1/conversations/{conv_id}/messages", headers=headers_a, json={
        "question": "What is the recipe for chocolate soufflé in 1920s Paris?",
        "top_k": 4,
    })
    assert ask_unknown.status_code == 200
    assert ask_unknown.json()["assistant_message"]["insufficient_evidence"] is True

    # Export conversation
    exp = await client.get(f"/api/v1/conversations/{conv_id}/export", headers=headers_a)
    assert exp.status_code == 200
    assert "EvidenceOS Assistant" in exp.text

    # 7. Knowledge Graph
    kg = await client.get(f"/api/v1/knowledge-graph?workspace_id={ws_id}", headers=headers_a)
    assert kg.status_code == 200
    kg_data = kg.json()
    assert kg_data["stats"]["node_count"] >= 1
    assert kg_data["stats"]["edge_count"] >= 1

    # 8. Analytics
    analytics = await client.get(f"/api/v1/analytics?workspace_id={ws_id}", headers=headers_a)
    assert analytics.status_code == 200
    summary = analytics.json()["summary"]
    assert summary["total_documents"] == 1
    assert summary["processed_documents"] == 1
    assert summary["total_chunks"] >= 1
    assert summary["total_searches"] >= 3

    # 9. Evaluation Laboratory
    ds = await client.post("/api/v1/evaluations/datasets", headers=headers_a, json={
        "workspace_id": ws_id,
        "name": "Core RAG Benchmark",
        "description": "Deterministic IR and grounding test set",
    })
    assert ds.status_code == 201
    ds_id = ds.json()["id"]

    q = await client.post(f"/api/v1/evaluations/datasets/{ds_id}/questions", headers=headers_a, json={
        "question": "What metrics measure deterministic retrieval quality?",
        "expected_answer": "Precision@K, Recall@K, MRR, and NDCG measure deterministic retrieval quality.",
        "expected_document_ids": [doc_id],
        "category": "evaluation",
    })
    assert q.status_code == 201

    run = await client.post("/api/v1/evaluations/runs", headers=headers_a, json={
        "dataset_id": ds_id,
        "name": "Hybrid RRF Baseline",
        "retrieval_mode": "hybrid",
        "top_k": 5,
    })
    assert run.status_code == 201, run.text
    run_data = run.json()
    assert run_data["status"] == "completed"
    assert run_data["hit_rate"] == 1.0
    assert run_data["mrr"] == 1.0
    assert run_data["judge_type"] == "deterministic_heuristic"

    # 10. Notifications
    notifs = await client.get("/api/v1/notifications", headers=headers_a)
    assert notifs.status_code == 200
    assert len(notifs.json()) >= 1

    # 11. SECURITY: Strict Cross-Workspace Tenant Isolation
    reg_b = await client.post("/api/v1/auth/register", json={
        "email": "bob@other-org.dev",
        "password": "StrongPassword456!",
        "full_name": "Bob Outsider",
    })
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # Bob MUST receive 403 on all of Alice's workspace resources
    assert (await client.get(f"/api/v1/workspaces/{ws_id}", headers=headers_b)).status_code == 403
    assert (await client.get(f"/api/v1/documents?workspace_id={ws_id}", headers=headers_b)).status_code == 403
    assert (await client.get(f"/api/v1/documents/{doc_id}", headers=headers_b)).status_code == 403
    assert (await client.post("/api/v1/search", headers=headers_b, json={"workspace_id": ws_id, "query": "BM25"})).status_code == 403
    assert (await client.get(f"/api/v1/conversations/{conv_id}", headers=headers_b)).status_code == 403
    assert (await client.get(f"/api/v1/knowledge-graph?workspace_id={ws_id}", headers=headers_b)).status_code == 403
    assert (await client.get(f"/api/v1/analytics?workspace_id={ws_id}", headers=headers_b)).status_code == 403
    assert (await client.get(f"/api/v1/evaluations/runs?workspace_id={ws_id}", headers=headers_b)).status_code == 403
