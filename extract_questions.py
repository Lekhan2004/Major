import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEST_FILE = ROOT / "test_data/test_11.jsonl"
OUTPUT_FILE = ROOT / "extracted_questions.txt"

def extract_questions():
    questions = []
    with TEST_FILE.open("r", encoding="utf-8") as f:
        for line in f:
            if line.strip():
                data = json.loads(line)
                questions.append(data["question"].replace("\n", " "))
    
    with OUTPUT_FILE.open("w", encoding="utf-8") as out:
        for q in questions:
            out.write(q + "\n")
            
    print(f"✅ Extracted {len(questions)} questions and saved to {OUTPUT_FILE.name}")

if __name__ == "__main__":
    extract_questions()
