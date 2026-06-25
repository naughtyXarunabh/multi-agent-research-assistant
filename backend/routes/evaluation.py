from __future__ import annotations

import json
import time
from typing import AsyncGenerator

from fastapi import APIRouter, Depends
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from backend.auth import get_optional_user
from backend.database import get_async_session, User, EvalRun
from backend.models.schemas import EvalRunRequest, EvalRunResponse
from backend.rag import hybrid_search, rerank_documents
from backend.ollama_client import ollama
from backend.config import get_settings

router = APIRouter(prefix="/api/eval", tags=["evaluation"])
settings = get_settings()


@router.get("/runs")
async def list_eval_runs(db: AsyncSession = Depends(get_async_session)):
    result = await db.execute(select(EvalRun).order_by(desc(EvalRun.created_at)).limit(20))
    runs = result.scalars().all()
    return {
        "runs": [
            EvalRunResponse(
                id=r.id, model=r.model, num_questions=r.num_questions,
                hit_rate=r.hit_rate, mrr=r.mrr, avg_term_overlap=r.avg_term_overlap,
                passed=r.passed, failed=r.failed, duration_s=r.duration_s,
            )
            for r in runs
        ]
    }


@router.post("/run")
async def run_eval(
    req: EvalRunRequest,
    db: AsyncSession = Depends(get_async_session),
    user: User | None = Depends(get_optional_user),
):
    import importlib.resources
    import json as json_mod

    eval_file = "eval/questions.json"
    try:
        with open(eval_file) as f:
            questions = json_mod.load(f)
    except FileNotFoundError:
        return {"error": "eval/questions.json not found"}

    questions = questions[:req.num_questions]
    model = req.model or settings.default_model

    start = time.time()
    passed = 0
    failed = 0
    hit_rate = 0.0
    mrr = 0.0
    total_overlap = 0.0

    for i, q in enumerate(questions):
        query = q.get("query", "")
        expected = q.get("expected", "")

        results = await hybrid_search(query, top_k=10)
        if results:
            results = rerank_documents(query, results, top_k=5)

        retrieved_texts = [r["content"].lower() for r in results]
        expected_lower = expected.lower()

        hit = any(expected_lower in text for text in retrieved_texts)
        if hit:
            passed += 1
            for rank, text in enumerate(retrieved_texts):
                if expected_lower in text:
                    mrr += 1.0 / (rank + 1)
                    break
        else:
            failed += 1

        gen_response = await ollama.chat(
            model=model,
            messages=[{"role": "user", "content": f"Answer briefly: {query}"}],
            max_tokens=100,
        )

        expected_words = set(expected_lower.split())
        response_words = set(gen_response.lower().split())
        overlap = len(expected_words & response_words) / max(len(expected_words), 1)
        total_overlap += overlap

    duration = time.time() - start
    n = len(questions)
    hit_rate = passed / n if n else 0
    mrr = mrr / n if n else 0
    avg_overlap = total_overlap / n if n else 0

    eval_run = EvalRun(
        model=model, num_questions=n,
        hit_rate=hit_rate, mrr=mrr, avg_term_overlap=avg_overlap,
        passed=passed, failed=failed, duration_s=duration,
    )
    db.add(eval_run)
    await db.commit()
    await db.refresh(eval_run)

    return EvalRunResponse(
        id=eval_run.id, model=eval_run.model, num_questions=eval_run.num_questions,
        hit_rate=eval_run.hit_rate, mrr=eval_run.mrr, avg_term_overlap=eval_run.avg_term_overlap,
        passed=eval_run.passed, failed=eval_run.failed, duration_s=eval_run.duration_s,
    )
