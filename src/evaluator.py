"""
evaluator.py — Compare AI output JSON against ground truth.
"""

import json
from pathlib import Path


def load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def evaluate_list_field(predicted: list, ground_truth: list, key: str) -> dict:
    """Field-level accuracy for list fields (equipment, materials, steps)."""
    pred_names = {str(item.get(key, "")).lower().strip() for item in predicted}
    gt_names = {str(item.get(key, "")).lower().strip() for item in ground_truth}

    if not gt_names:
        return {"precision": 1.0, "recall": 1.0, "f1": 1.0}

    tp = len(pred_names & gt_names)
    precision = tp / len(pred_names) if pred_names else 0.0
    recall = tp / len(gt_names)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {"precision": round(precision, 3), "recall": round(recall, 3), "f1": round(f1, 3)}


def evaluate(predicted_path: str, ground_truth_path: str) -> dict:
    pred = load_json(predicted_path)
    gt = load_json(ground_truth_path)

    results = {}

    # Equipment
    results["equipmentRequirements"] = evaluate_list_field(
        pred.get("equipmentRequirements", []),
        gt.get("equipmentRequirements", []),
        "name"
    )

    # Materials
    results["materialRequirements"] = evaluate_list_field(
        pred.get("materialRequirements", []),
        gt.get("materialRequirements", []),
        "name"
    )

    # Steps count match
    pred_steps = len(pred.get("steps", []))
    gt_steps = len(gt.get("steps", []))
    results["steps"] = {
        "predicted_count": pred_steps,
        "ground_truth_count": gt_steps,
        "count_match": pred_steps == gt_steps
    }

    # Schema pass rate (did all required fields exist?)
    required_fields = ["documentTitle", "equipmentRequirements", "materialRequirements", "steps"]
    missing = [f for f in required_fields if f not in pred or pred[f] is None]
    results["schema"] = {
        "missing_fields": missing,
        "pass": len(missing) == 0
    }

    # Overall score
    scores = [
        results["equipmentRequirements"]["f1"],
        results["materialRequirements"]["f1"],
    ]
    results["overall_f1"] = round(sum(scores) / len(scores), 3)

    return results


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: python evaluator.py <predicted.json> <ground_truth.json>")
        sys.exit(1)

    report = evaluate(sys.argv[1], sys.argv[2])
    print(json.dumps(report, indent=2))
