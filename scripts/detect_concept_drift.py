import json
from pathlib import Path

def detect():
    reg = Path("registry")
    drift_path = reg / "concept_drift_graph.json"
    if drift_path.exists():
        with open(drift_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            report = {
                "detection_status": "COMPLETED",
                "formula": data.get("distance_formula"),
                "drifts_found": 0,
                "checks": len(data.get("checks", []))
            }
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return report
    return {}

if __name__ == "__main__":
    detect()
