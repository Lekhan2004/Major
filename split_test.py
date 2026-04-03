import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEST_FILE = ROOT / "test.jsonl"
OUT_DIR = ROOT / "test_data"

def split_jsonl():
    # Create the output directory
    OUT_DIR.mkdir(exist_ok=True)
    
    with TEST_FILE.open("r", encoding="utf-8") as f:
        lines = f.readlines()
        
    print(f"Total lines read: {len(lines)}")
    
    for i in range(12):
        # Files 1 to 12 get exactly 100 lines
        start_idx = i * 100
        end_idx = (i + 1) * 100
        chunk = lines[start_idx:end_idx]
        
        file_path = OUT_DIR / f"test_{i + 1}.jsonl"
        with file_path.open("w", encoding="utf-8") as out:
            out.writelines(chunk)
            
    # The 13th file gets everything that's left (from line 1200 onwards)
    chunk_13 = lines[1200:]
    file_path_13 = OUT_DIR / "test_13.jsonl"
    with file_path_13.open("w", encoding="utf-8") as out:
        out.writelines(chunk_13)
        
    print(f"✅ Successfully split into 13 files inside {OUT_DIR.name}/")
    print(f"Files test_1.jsonl through test_12.jsonl have 100 lines each.")
    print(f"File test_13.jsonl has the remaining {len(chunk_13)} lines.")

if __name__ == "__main__":
    split_jsonl()
