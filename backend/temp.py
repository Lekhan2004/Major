import json

input_file = "mistral_gsm8k_hallucination_annotated_4.jsonl"

with open(input_file, "r", encoding="utf-8") as f:
    questions = [
        json.loads(line)["problem"]
        for line in f
        if line.strip()
    ]

for i, question in enumerate(questions, start=1):
    print(f"{i}. {question}")