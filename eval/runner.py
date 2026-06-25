#!/usr/bin/env python3
from __future__ import annotations

import json
import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from backend.rag import hybrid_search, rerank_documents
from backend.ollama_client import ollama


def load_questions(path: str = "eval/questions.json") -> list[dict]:
    with open(path) as f:
        return json.load(f)


async def run_eval(num_questions: int = 10, model: str | None = None) -> dict:
    questions = load_questions()[:num_questions]
    model = model or "llama3.2"

    print(f"Running eval: {num_questions} questions, model={model}")
    start = time.time()
    passed = 0
    failed = 0
    reciprocal_ranks = []
    overlaps = []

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
                    reciprocal_ranks.append(1.0 / (rank + 1))
                    break
        else:
            failed += 1
            reciprocal_ranks.append(0.0)

        gen_response = await ollama.chat(
            model=model,
            messages=[{"role": "user", "content": f"Answer briefly: {query}"}],
            max_tokens=100,
        )

        expected_words = set(expected_lower.split())
        response_words = set(gen_response.lower().split())
        overlap = len(expected_words & response_words) / max(len(expected_words), 1)
        overlaps.append(overlap)

        if (i + 1) % 5 == 0:
            print(f"  Progress: {i + 1}/{num_questions}")

    duration = time.time() - start
    n = len(questions)
    hit_rate = passed / n if n else 0
    mrr = sum(reciprocal_ranks) / n if n else 0
    avg_overlap = sum(overlaps) / n if n else 0

    results = {
        "total_questions": n,
        "hit_rate_at_k": hit_rate,
        "mrr": mrr,
        "top_k": 5,
        "eval_sample_size": n,
        "avg_term_overlap": avg_overlap,
        "duration_s": round(duration, 2),
        "passed": passed,
        "failed": failed,
    }

    print("\n=== Retrieval Eval ===")
    print(f"  Hit Rate: {hit_rate:.3f}")
    print(f"  MRR: {mrr:.3f}")
    print(f"  Passed: {passed}/{n}")
    print(f"\n=== Generation Eval ===")
    print(f"  Avg Term Overlap: {avg_overlap:.3f}")
    print(f"  Duration: {duration:.1f}s")

    return results


if __name__ == "__main__":
    import asyncio
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    asyncio.run(run_eval(num_questions=n))
