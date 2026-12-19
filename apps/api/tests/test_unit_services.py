import os
import sys

API_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if API_DIR not in sys.path:
    sys.path.insert(0, API_DIR)

from app.services.evaluation import compute_groundedness_metrics, compute_ir_metrics  # noqa: E402
from app.services.ingestion import ExtractedPage, chunk_pages  # noqa: E402
from app.services.knowledge_graph import extract_entities  # noqa: E402


def test_all_chunking_strategies():
    pages = [
        ExtractedPage(
            page_number=1,
            text=(
                "EvidenceOS processes research papers asynchronously.\n\n"
                "Each chunk retains its source page reference so citations remain verifiable. "
                "Hybrid search combines BM25 keyword scores with vector cosine similarity.\n\n"
                "Knowledge graphs connect people, organizations, concepts, and technologies across documents."
            ),
        )
    ]
    for strategy in ("fixed", "recursive", "paragraph", "semantic"):
        chunks = chunk_pages(pages, strategy=strategy, chunk_size=180, chunk_overlap=30)
        assert len(chunks) >= 1, f"Strategy {strategy} produced no chunks"
        for ch in chunks:
            assert ch.page_numbers == [1]
            assert ch.content.strip()


def test_entity_extraction():
    text = (
        "Researchers at Stanford University built a Knowledge Graph using FastAPI, PostgreSQL, "
        "and pgvector. Alice Smith presented the Retrieval Augmented Generation system."
    )
    entities = extract_entities(text)
    names = {e[0].lower() for e in entities}
    assert any("fastapi" in n for n in names)
    assert any("postgresql" in n for n in names)
    assert any("pgvector" in n for n in names)


def test_ir_and_groundedness_metrics():
    ir = compute_ir_metrics(["d2", "d1", "d3"], ["d1", "d4"], k=3)
    assert ir["hit"] == 1.0
    assert ir["mrr"] == 0.5
    assert ir["recall_at_k"] == 0.5
    assert ir["ndcg"] > 0.0

    gr = compute_groundedness_metrics(
        answer="Hybrid search uses BM25 and vectors [1].",
        expected_answer="Hybrid search combines BM25 and vector similarity.",
        evidence_texts=["Hybrid search uses BM25 and vector cosine similarity."],
        num_sources=2,
    )
    assert gr["citation_precision"] == 1.0
    assert gr["faithfulness"] > 0.5
    assert gr["answer_relevance"] > 0.4
