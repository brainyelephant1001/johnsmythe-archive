"""Local reviewer tool; no public assessment endpoint and no release switch."""
import argparse
import json
from pathlib import Path
from report_safety import assess_paid_draft


def main():
    parser = argparse.ArgumentParser(description="Assess a local paid-report draft; never releases it")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = json.loads(args.input.read_text(encoding="utf-8"))
    result = assess_paid_draft(data["question"], data["records"], data.get("claims"),
                               source_errors=data.get("source_errors"))
    # Exclusive creation prevents accidental overwriting of a review record.
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main()
