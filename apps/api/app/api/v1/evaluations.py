from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, require_workspace_member
from app.db.session import get_db
from app.models import EvaluationDataset, EvaluationQuestion, EvaluationResult, EvaluationRun, User, WorkspaceRole
from app.services.evaluation import run_evaluation

router = APIRouter(prefix="/evaluations", tags=["AI Evaluation Laboratory"])


class DatasetCreate(BaseModel):
    workspace_id: UUID
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None
    version: str = Field(default="1.0.0")


class QuestionCreate(BaseModel):
    question: str = Field(min_length=1)
    expected_answer: str = Field(min_length=1)
    expected_document_ids: list[str] = Field(default_factory=list)
    category: Optional[str] = None
    difficulty: str = Field(default="medium")


class RunCreate(BaseModel):
    dataset_id: UUID
    name: str = Field(min_length=1, max_length=255)
    retrieval_mode: str = Field(default="hybrid")
    top_k: int = Field(default=5, ge=1, le=20)
    keyword_weight: float = Field(default=0.45, ge=0.0, le=1.0)
    vector_weight: float = Field(default=0.55, ge=0.0, le=1.0)
    use_rerank: bool = True


def _serialize_run(r: EvaluationRun) -> dict:
    return {
        "id": str(r.id),
        "dataset_id": str(r.dataset_id),
        "workspace_id": str(r.workspace_id),
        "name": r.name,
        "status": r.status,
        "retrieval_mode": r.retrieval_mode,
        "top_k": r.top_k,
        "embedding_model": r.embedding_model,
        "llm_model": r.llm_model,
        "judge_type": r.judge_type,
        "precision_at_k": r.precision_at_k,
        "recall_at_k": r.recall_at_k,
        "mrr": r.mrr,
        "ndcg": r.ndcg,
        "hit_rate": r.hit_rate,
        "answer_relevance": r.answer_relevance,
        "citation_precision": r.citation_precision,
        "faithfulness": r.faithfulness,
        "avg_latency_ms": r.avg_latency_ms,
        "total_questions": r.total_questions,
        "config": r.config or {},
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "completed_at": r.completed_at.isoformat() if r.completed_at else None,
    }


@router.get("/datasets")
async def list_datasets(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    datasets = (
        await db.execute(
            select(EvaluationDataset)
            .where(EvaluationDataset.workspace_id == workspace_id)
            .order_by(EvaluationDataset.created_at.desc())
        )
    ).scalars().all()
    return [
        {
            "id": str(d.id),
            "workspace_id": str(d.workspace_id),
            "name": d.name,
            "description": d.description,
            "version": d.version,
            "question_count": d.question_count,
            "created_at": d.created_at.isoformat() if d.created_at else None,
        }
        for d in datasets
    ]


@router.post("/datasets", status_code=status.HTTP_201_CREATED)
async def create_dataset(
    payload: DatasetCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, payload.workspace_id, current_user, WorkspaceRole.EDITOR)
    ds = EvaluationDataset(
        workspace_id=payload.workspace_id,
        created_by_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description,
        version=payload.version,
    )
    db.add(ds)
    await db.flush()
    return {
        "id": str(ds.id),
        "workspace_id": str(ds.workspace_id),
        "name": ds.name,
        "description": ds.description,
        "version": ds.version,
        "question_count": 0,
    }


@router.get("/datasets/{dataset_id}/questions")
async def list_questions(
    dataset_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ds = (await db.execute(select(EvaluationDataset).where(EvaluationDataset.id == dataset_id))).scalar_one_or_none()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    await require_workspace_member(db, ds.workspace_id, current_user)
    questions = (
        await db.execute(select(EvaluationQuestion).where(EvaluationQuestion.dataset_id == dataset_id))
    ).scalars().all()
    return [
        {
            "id": str(q.id),
            "question": q.question,
            "expected_answer": q.expected_answer,
            "expected_document_ids": q.expected_document_ids or [],
            "category": q.category,
            "difficulty": q.difficulty,
        }
        for q in questions
    ]


@router.post("/datasets/{dataset_id}/questions", status_code=status.HTTP_201_CREATED)
async def add_question(
    dataset_id: UUID,
    payload: QuestionCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ds = (await db.execute(select(EvaluationDataset).where(EvaluationDataset.id == dataset_id))).scalar_one_or_none()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    await require_workspace_member(db, ds.workspace_id, current_user, WorkspaceRole.EDITOR)
    q = EvaluationQuestion(
        dataset_id=ds.id,
        question=payload.question.strip(),
        expected_answer=payload.expected_answer.strip(),
        expected_document_ids=payload.expected_document_ids,
        category=payload.category,
        difficulty=payload.difficulty,
    )
    db.add(q)
    ds.question_count = (ds.question_count or 0) + 1
    await db.flush()
    return {
        "id": str(q.id),
        "question": q.question,
        "expected_answer": q.expected_answer,
        "expected_document_ids": q.expected_document_ids,
        "category": q.category,
        "difficulty": q.difficulty,
    }


@router.get("/runs")
async def list_runs(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await require_workspace_member(db, workspace_id, current_user)
    runs = (
        await db.execute(
            select(EvaluationRun)
            .where(EvaluationRun.workspace_id == workspace_id)
            .order_by(EvaluationRun.created_at.desc())
        )
    ).scalars().all()
    return [_serialize_run(r) for r in runs]


@router.post("/runs", status_code=status.HTTP_201_CREATED)
async def trigger_run(
    payload: RunCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    ds = (await db.execute(select(EvaluationDataset).where(EvaluationDataset.id == payload.dataset_id))).scalar_one_or_none()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found")
    await require_workspace_member(db, ds.workspace_id, current_user, WorkspaceRole.EDITOR)
    run = await run_evaluation(
        db=db,
        dataset=ds,
        name=payload.name.strip(),
        initiated_by_id=current_user.id,
        retrieval_mode=payload.retrieval_mode,
        top_k=payload.top_k,
        keyword_weight=payload.keyword_weight,
        vector_weight=payload.vector_weight,
        use_rerank=payload.use_rerank,
    )
    return _serialize_run(run)


@router.get("/runs/{run_id}")
async def get_run_details(
    run_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    run = (await db.execute(select(EvaluationRun).where(EvaluationRun.id == run_id))).scalar_one_or_none()
    if not run:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evaluation run not found")
    await require_workspace_member(db, run.workspace_id, current_user)
    results = (
        await db.execute(select(EvaluationResult).where(EvaluationResult.run_id == run.id))
    ).scalars().all()
    data = _serialize_run(run)
    data["results"] = [
        {
            "id": str(res.id),
            "question_text": res.question_text,
            "expected_answer": res.expected_answer,
            "generated_answer": res.generated_answer,
            "retrieved_document_ids": res.retrieved_document_ids or [],
            "expected_document_ids": res.expected_document_ids or [],
            "precision_at_k": res.precision_at_k,
            "recall_at_k": res.recall_at_k,
            "mrr": res.mrr,
            "ndcg": res.ndcg,
            "hit": res.hit,
            "answer_relevance": res.answer_relevance,
            "citation_precision": res.citation_precision,
            "faithfulness": res.faithfulness,
            "latency_ms": res.latency_ms,
        }
        for res in results
    ]
    return data
