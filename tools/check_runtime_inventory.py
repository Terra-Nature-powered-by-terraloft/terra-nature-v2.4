"""Check inventory completeness against Git index. Not a functional test or 42-module certificate."""
import csv
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
tracked = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")) - {""}
prefixes = ("app/", "components/", "hooks/", "kappa/", "lib/")
suffixes = (".py", ".ts", ".tsx", ".js")
expected = {p for p in tracked if p.startswith(prefixes) and p.endswith(suffixes)
            and "/tests/" not in p and not p.endswith("/__init__.py")}
with (ROOT / "docs/validation/terranode-runtime-inventory.tsv").open(encoding="utf-8", newline="") as handle:
    rows = list(csv.DictReader(handle, delimiter="\t"))
paths = [r["path"] for r in rows]
if len(paths) != len(set(paths)):
    raise SystemExit("Duplicate source path")
if set(paths) != expected:
    raise SystemExit(f"Inventory drift: missing={sorted(expected-set(paths))}, obsolete={sorted(set(paths)-expected)}")
valid = {"targeted", "indirect", "static_only", "compile_only", "no_target"}
for row in rows:
    kind = row["candidate_evidence_type"]
    refs = row["test_sources"].split(";") if row["test_sources"] else []
    if not row["implemented_behavior"].strip() or kind not in valid:
        raise SystemExit(f"Invalid inventory row: {row}")
    if (kind in {"targeted", "indirect", "static_only"}) != bool(refs):
        raise SystemExit(f"Inconsistent test references: {row['path']}")
    if any(ref not in tracked or not ref.startswith(("tests/", "kappa/tests/")) for ref in refs):
        raise SystemExit(f"Missing test reference: {row['path']}")
print(f"Runtime inventory: {len(rows)} tracked files; evidence mapping {dict(sorted(Counter(r['candidate_evidence_type'] for r in rows).items()))}")
print("42-function requirements baseline: OPEN (no canonical list); no module completion inferred.")
