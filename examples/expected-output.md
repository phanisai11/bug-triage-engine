"""Expected triage output for examples/sample-app.log (md format)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
from bugtriage.parser import parse_log
from bugtriage.triage import triage
from bugtriage.report import to_markdown

entries = parse_log(Path("examples/sample-app.log").read_text())
report = triage(entries)
print(to_markdown(report))
print("---JSON---")
from bugtriage.report import to_json
print(to_json(report))
