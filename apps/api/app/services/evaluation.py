"""AI Evaluation Laboratory runner and deterministic IR / groundedness metrics."""

import math
import re
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import EvaluationDataset, EvaluationQuestion, EvaluationResult, EvaluationRun
from app.services.providers import get_llm_provider, tokenize
from app.services.retrieval import hybrid_search


def compute_ir_metrics(retrieved_ids: list[str], expected_ids: list[str], k: int) -> dict[str, float]:
    """Compute deterministic Information Retrieval metrics: Precision@K, Recall@K, MRR, NDCG, Hit."""
    if not expected_ids:
        return {"precision_at_k": 0.0, "recall_at_k": 0.0, "mrr": 0.0, "ndcg": 0.0, "hit": 0.0}

    top = retrieved_ids[:k]
    expected_set = set(str(x) for x in expected_ids)
    hits = [1 if str(doc_id) in expected_set else 0 for doc_id in top]

    precision = sum(hits) / max(len(top), 1)
    recall = sum(hits) / len(expected_set)
    hit = 1.0 if any(hits) else 0.0

    mrr = 0.0
    for idx, h in enumerate(hits, start=1):
        if h:
            mrr = 1.0 / idx
            break

    dcg = sum(h / math.log2(idx + 1) for idx, h in enumerate(hits, start=1))
    ideal_hits = [1] * min(len(expected_set), k)
    idcg = sum(h / math.log2(idx + 1) for idx, h in enumerate(ideal_hits, start=1))
    ndcg = (dcg / idcg) if idcg > 0 else 0.0

    return {
        "precision_at_k": round(precision, 4),
        "recall_at_k": round(recall, 4),
        "mrr": round(mrr, 4),
        "ndcg": round(ndcg, 4),
        "hit": hit,
    }


def compute_groundedness_metrics(
    answer: str,
    expected_answer: str,
    evidence_texts: list[str],
    num_sources: int,
) -> dict[str, float]:
    """Compute deterministic heuristic metrics for answer relevance, citation precision, and faithfulness.

    Clearly distinguished from model-judged metrics via `judge_type='deterministic_heuristic'`.
    """
    ans_tokens = set(tokenize(answer))
    exp_tokens = set(tokenize(expected_answer))
    ev_tokens = set(tokenize(" ".join(evidence_texts)))

    relevance = (len(ans_tokens & exp_tokens) / max(len(exp_tokens), 1)) if exp_tokens else 0.0
    faithfulness = (len(ans_tokens & ev_tokens) / max(len(ans_tokens), 1)) if ans_tokens else 0.0

    cited = [int(m) for m in re.findall(r"\[(\d+)\]", answer)]
    if cited and num_sources > 0:
        valid_cited = [c for c in cited if 1 <= c <= num_sources]
        citation_precision = len(valid_cited) / len(cited)
    else:
        citation_precision = 0.0

    return {
        "answer_relevance": round(min(1.0, relevance), 4),
        "citation_precision": round(min(1.0, citation_precision), 4),
        "faithfulness": round(min(1.0, faithfulness), 4),
    }


async def run_evaluation(
    db: AsyncSession,
    dataset: EvaluationDataset,
    name: str,
    initiated_by_id: Optional[UUID],
    retrieval_mode: str = "hybrid",
    top_k: int = 5,
    keyword_weight: float = 0.45,
    vector_weight: float = 0.55,
    use_rerank: bool = True,
) -> EvaluationRun:
    questions = (
        await db.execute(select(EvaluationQuestion).where(EvaluationQuestion.dataset_id == dataset.id))
    ).scalars().all()

    run = EvaluationRun(
        dataset_id=dataset.id,
        workspace_id=dataset.workspace_id,
        initiated_by_id=initiated_by_id,
        name=name,
        status="running",
        retrieval_mode=retrieval_mode,
        top_k=top_k,
        embedding_model="local-hash-384",
        llm_model="local-extractive",
        config={
            "keyword_weight": keyword_weight,
            "vector_weight": vector_weight,
            "use_rerank": use_rerank,
        },
        judge_type="deterministic_heuristic",
        total_questions=len(questions),
        started_at=datetime.now(timezone.utc),
    )
    db.add(run)
    await db.flush()

    llm = get_llm_provider()
    totals = {
        "precision_at_k": 0.0,
        "recall_at_k": 0.0,
        "mrr": 0.0,
        "ndcg": 0.0,
        "hit_rate": 0.0,
        "answer_relevance": 0.0,
        "citation_precision": 0.0,
        "faithfulness": 0.0,
        "latency_ms": 0.0,
    }

    for q in questions:
        retrieved, latency_ms = await hybrid_search(
            db=db,
            workspace_id=dataset.workspace_id,
            query=q.question,
            mode=retrieval_mode,
            top_k=top_k,
            keyword_weight=keyword_weight,
            vector_weight=vector_weight,
            use_rerank=use_rerank,
        )
        retrieved_doc_ids = list(dict.fromkeys(r.document_id for r in retrieved))
        expected_doc_ids = [str(x) for x in (q.expected_document_ids or [])]

        ev_chunks = [
            {
                "document_id": r.document_id,
                "document_title": r.document_title,
                "content": r.content,
                "page_numbers": r.page_numbers,
                "score": r.score,
            }
            for r in retrieved
        ]
        gen = await llm.generate_grounded_answer(q.question, ev_chunks)
        answer = gen["answer"]

        ir = compute_ir_metrics(retrieved_doc_ids, expected_doc_ids, k=top_k)
        gr = compute_groundedness_metrics(
            answer=answer,
            expected_answer=q.expected_answer,
            evidence_texts=[r.content for r in retrieved],
            num_sources=len(retrieved),
        )

        result = EvaluationResult(
            run_id=run.id,
            question_id=q.id,
            question_text=q.question,
            expected_answer=q.expected_answer,
            generated_answer=answer,
            retrieved_document_ids=retrieved_doc_ids,
            expected_document_ids=expected_doc_ids,
            precision_at_k=ir["precision_at_k"],
            recall_at_k=ir["recall_at_k"],
            mrr=ir["mrr"],
            ndcg=ir["ndcg"],
            hit=bool(ir["hit"]),
            answer_relevance=gr["answer_relevance"],
            citation_precision=gr["citation_precision"],
            faithfulness=gr["faithfulness"],
            latency_ms=latency_ms,
        )
        db.add(result)

        totals["precision_at_k"] += ir["precision_at_k"]
        totals["recall_at_k"] += ir["recall_at_k"]
        totals["mrr"] += ir["mrr"]
        totals["ndcg"] += ir["ndcg"]
        totals["hit_rate"] += ir["hit"]
        totals["answer_relevance"] += gr["answer_relevance"]
        totals["citation_precision"] += gr["citation_precision"]
        totals["faithfulness"] += gr["faithfulness"]
        totals["latency_ms"] += latency_ms

    n = max(len(questions), 1)
    run.precision_at_k = round(totals["precision_at_k"] / n, 4)
    run.recall_at_k = round(totals["recall_at_k"] / n, 4)
    run.mrr = round(totals["mrr"] / n, 4)
    run.ndcg = round(totals["ndcg"] / n, 4)
    run.hit_rate = round(totals["hit_rate"] / n, 4)
    run.answer_relevance = round(totals["answer_relevance"] / n, 4)
    run.citation_precision = round(totals["citation_precision"] / n, 4)
    run.faithfulness = round(totals["faithfulness"] / n, 4)
    run.avg_latency_ms = round(totals["latency_ms"] / n, 2)
    run.status = "completed"
    run.completed_at = datetime.now(timezone.utc)
    await db.flush()
    return run
