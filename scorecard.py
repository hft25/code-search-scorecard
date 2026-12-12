"""Compare ranked code-search exports on labeled queries."""

import argparse
import json
from pathlib import Path, PurePosixPath
from statistics import mean
from typing import Any


def _object(value: object, where: str) -> dict:
    if not isinstance(value, dict):
        raise ValueError(f"{where} must be an object")
    return value


def _text(value: object, where: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{where} must be a nonempty string")
    return value


def _path(value: object, where: str) -> str:
    return PurePosixPath(_text(value, where).replace("\\", "/")).as_posix()


def _score_response(
    response: object, relevant: set[str], k: int, where: str
) -> dict[str, Any]:
    """Score file-level relevance at the original chunk ranks."""
    response = _object(response, where)
    if response.get("success") is not True:
        raise ValueError(f"{where} must be a successful search response")
    if response.get("offset", 0) != 0:
        raise ValueError(f"{where} must start at rank 1 (offset 0)")
    results = response.get("results", [])
    if not isinstance(results, list):
        raise ValueError(f"{where}.results must be a list")

    hits = {}
    # 重复片段保留原排名位置，同一相关文件只计一次命中。
    for rank, result in enumerate(results[:k], start=1):
        row_location = f"{where}.results[{rank - 1}]"
        row = _object(result, row_location)
        file = _path(row.get("file_path"), f"{row_location}.file_path")
        if file in relevant:
            hits.setdefault(file, rank)

    first_rank = min(hits.values(), default=None)
    return {
        "recall_at_k": len(hits) / len(relevant),
        "reciprocal_rank_at_k": 1 / first_rank if first_rank is not None else 0.0,
        "first_relevant_rank": first_rank,
        "hits": [{"file_path": path, "rank": rank} for path, rank in hits.items()],
        "missing_files": sorted(relevant - hits.keys()),
    }


def _averages(rows: list[dict], side: str) -> dict[str, float]:
    return {
        "recall_at_k": mean(row[side]["recall_at_k"] for row in rows),
        "mrr_at_k": mean(row[side]["reciprocal_rank_at_k"] for row in rows),
    }


def compare(document: object, k: int) -> dict[str, Any]:
    """Compare two sets of ranked results and identify per-query regressions."""
    if k < 1:
        raise ValueError("k must be positive")

    queries = _object(document, "input").get("queries")
    if not isinstance(queries, list) or not queries:
        raise ValueError("queries must be a nonempty list")

    seen_ids = set()
    rows = []
    for index, entry in enumerate(queries):
        entry = _object(entry, f"queries[{index}]")
        identifier = _text(entry.get("id"), f"queries[{index}].id")
        if identifier in seen_ids:
            raise ValueError(f"duplicate query ID: {identifier}")
        seen_ids.add(identifier)
        labels = entry.get("relevant_files")
        if not isinstance(labels, list) or not labels:
            raise ValueError(f"{identifier}.relevant_files must be a nonempty list")
        relevant = {_path(path, f"{identifier}.relevant_files") for path in labels}
        before = _score_response(
            entry.get("baseline"), relevant, k, f"{identifier}.baseline"
        )
        after = _score_response(
            entry.get("candidate"), relevant, k, f"{identifier}.candidate"
        )
        regressed = [
            metric
            for metric in ("recall_at_k", "reciprocal_rank_at_k")
            if after[metric] < before[metric]
        ]
        rows.append({
            "id": identifier,
            "baseline": before,
            "candidate": after,
            "regressed_metrics": regressed,
        })

    return {
        "k": k,
        "query_count": len(rows),
        "baseline": _averages(rows, "baseline"),
        "candidate": _averages(rows, "candidate"),
        "regressed_query_ids": [row["id"] for row in rows if row["regressed_metrics"]],
        "queries": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON with labels and search responses")
    parser.add_argument("--k", type=int, default=3, help="number of chunks to score")
    args = parser.parse_args(argv)
    try:
        document = json.loads(args.input.read_text(encoding="utf-8-sig"))
        report = compare(document, args.k)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(report, indent=2, sort_keys=True))
    return int(bool(report["regressed_query_ids"]))


if __name__ == "__main__":
    raise SystemExit(main())
