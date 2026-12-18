"""Writes the JSON Schema file:  uv run python -m researchgraph_schema.export"""

import json
from pathlib import Path

from researchgraph_schema.extraction import PaperExtraction

SCHEMA_PATH = Path(__file__).parents[2] / "extraction.schema.json"


def schema_json() -> str:
    return json.dumps(PaperExtraction.model_json_schema(), indent=2) + "\n"


if __name__ == "__main__":
    SCHEMA_PATH.write_text(schema_json(), encoding="utf-8")
    print(f"Wrote {SCHEMA_PATH}")
