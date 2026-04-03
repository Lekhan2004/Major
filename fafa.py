import json
from pathlib import Path

# Paths
ROOT = Path(__file__).resolve().parent
EVAL_FILE = ROOT / "gsm1k_random50_eval.json"
ORIGINAL_TEST_FILE = ROOT / "test.jsonl"
OUTPUT_FILE = ROOT / "test_50_only.jsonl"

def extract_to_jsonl():
    # 1. Get the dataset indices of the 50 evaluated questions
    with EVAL_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
        
    results = data.get("results", [])
    target_indices = {result["dataset_index"] for result in results}
    
    # 2. Extract those exact full lines from the original test.jsonl
    extracted_count = 0
    with ORIGINAL_TEST_FILE.open("r", encoding="utf-8") as handle, \
         OUTPUT_FILE.open("w", encoding="utf-8") as out:
         
        for idx, line in enumerate(handle, start=1):
            if idx in target_indices:
                out.write(line)
                extracted_count += 1
                
    print(f"✅ Successfully extracted {extracted_count} full questions (with complete answers) into {OUTPUT_FILE.name}")

if __name__ == "__main__":
    extract_to_jsonl()
