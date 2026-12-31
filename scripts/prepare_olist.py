from __future__ import annotations

import argparse
import json
from pathlib import Path

from atlas.config import DATA_DIR, OLIST_RAW_DIR
from atlas.data.olist import prepare_olist

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Prepare original Olist CSV tables for Atlas.")
    parser.add_argument("--input-dir", type=Path, default=OLIST_RAW_DIR)
    parser.add_argument("--output-dir", type=Path, default=DATA_DIR)
    args = parser.parse_args()
    result = prepare_olist(args.input_dir, args.output_dir)
    print(json.dumps(result, indent=2))
