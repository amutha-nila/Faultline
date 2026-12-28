import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from faultline.analytics.defect_model import evaluate_defect_classifier

DATASET = ROOT / "data" / "external" / "steel_plates_faults.csv"
OUTPUT = ROOT / "reports"
OUTPUT.mkdir(exist_ok=True)

results = evaluate_defect_classifier(DATASET)

report_path = OUTPUT / "defectdna_uci_evaluation.json"

report_path.write_text(
    json.dumps(results, indent=4),
    encoding="utf-8",
)

print("EVALUATION REPORT SAVED")
print(report_path)
print("\nModel metrics:")
print(json.dumps(results["model"], indent=4))
print("\nBaseline metrics:")
print(json.dumps(results["baseline"], indent=4))
