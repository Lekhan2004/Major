import json
import os
import re
import sys
import time
from pathlib import Path
import django

# Paths setups
ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "backend.settings")
sys.path.insert(0, str(BACKEND_DIR))
django.setup()

from rest_framework.test import APIRequestFactory  # noqa: E402
from aiagent.views import ChatAPIView  # noqa: E402

# New paths as requested
TEST_PATH = ROOT / "test_51.jsonl"
OUTPUT_PATH = ROOT / "1500_lines_rag_eval.json"
RETRIEVAL_MODE = os.getenv("RAG_MODE", "auto")

def extract_gold(answer_text: str) -> str:
    match = re.search(r"####\s*([^\n]+)", answer_text)
    raw = match.group(1) if match else answer_text
    return normalize_number(raw)


def normalize_number(text: str) -> str:
    cleaned = text.strip().replace(",", "").replace("$", "")
    match = re.findall(r"-?\d+(?:\.\d+)?", cleaned)
    if not match:
        return cleaned
    value = match[-1]
    if "." in value:
        try:
            numeric = float(value)
            if numeric.is_integer():
                return str(int(numeric))
            return str(numeric).rstrip("0").rstrip(".")
        except ValueError:
            return value
    return value


def extract_prediction(reply: str) -> str:
    patterns = [
        r"ANSWER:\s*([^\n]+)",
        r"####\s*([^\n]+)",
        r"\banswer is\s*([^\n.]+)",
    ]
    for pattern in patterns:
        match = re.search(pattern, reply, flags=re.IGNORECASE)
        if match:
            return normalize_number(match.group(1))
    return normalize_number(reply)


def load_samples() -> list[tuple[int, dict]]:
    rows = []
    with TEST_PATH.open("r", encoding="utf-8") as handle:
        for idx, line in enumerate(handle, start=1):
            if line.strip():
                rows.append((idx, json.loads(line)))
    # Sequential loading, no random sampling
    return rows


def run_eval() -> dict:
    factory = APIRequestFactory()
    view = ChatAPIView.as_view()
    samples = load_samples()
    count = len(samples)
    results = []
    matched = 0

    for sample_number, (idx, row) in enumerate(samples, start=1):
        question = row["question"]
        gold = extract_gold(row["answer"])
        started = time.time()
        request = factory.post(
            "/api/chat/",
            {"message": question, "retrieval_mode": RETRIEVAL_MODE},
            format="json",
        )
        response = view(request)
        elapsed = round(time.time() - started, 2)

        data = getattr(response, "data", {})
        reply = data.get("reply", "")
        predicted = extract_prediction(reply)
        is_match = predicted == gold
        matched += int(is_match)

        result = {
            "sample_number": sample_number,
            "dataset_index": idx,
            "gold": gold,
            "predicted": predicted,
            "matched": is_match,
            "rag_used": data.get("rag_used", False),
            "retrieval_mode": data.get("retrieval_mode", RETRIEVAL_MODE),
            "elapsed_sec": elapsed,
            "question": question,
            "reply_preview": reply[:500],
        }
        results.append(result)
        print(
            f"[{sample_number:02d}/{count}] idx={idx} gold={gold} pred={predicted} "
            f"matched={is_match} elapsed={elapsed}s"
        )
        
        # Prevent database timeouts during long LLM inferences
        from django.db import connection
        connection.close()

    report = {
        "source_file": str(TEST_PATH),
        "sample_count": count,
        "retrieval_mode": RETRIEVAL_MODE,
        "matched": matched,
        "accuracy_like": round(matched / count, 4) if count > 0 else 0,
        "results": results,
    }
    return report


if __name__ == "__main__":
    print(f"Starting evaluation on {TEST_PATH}...")
    report = run_eval()
    OUTPUT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved report to {OUTPUT_PATH}")
    print(
        f"Matched {report['matched']} / {report['sample_count']} "
        f"({report['accuracy_like']:.2%})"
    )
