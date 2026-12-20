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
with (ROOT / "docs/validation/terranode-functional-registry.tsv").open(encoding="utf-8", newline="") as handle:
    modules = list(csv.DictReader(handle, delimiter="\t"))
ids = [r["id"] for r in modules]
if ids != [f"M{i:02}" for i in range(1, 43)]:
    raise SystemExit("Functional registry must contain ordered unique M01-M42")
if set(r["group"] for r in modules) != set("ABCDEFGHIJKL") or len(set(r["name"] for r in modules)) != 42:
    raise SystemExit("Functional registry groups or names inconsistent")
for row in modules:
    paths = row["source_paths_or_related_code"].split(";") if row["source_paths_or_related_code"] else []
    tests = row["test_sources"].split(";") if row["test_sources"] else []
    if not all(row[k].strip() for k in ("name", "group_name", "requirement_summary", "remaining_acceptance_or_test")):
        raise SystemExit(f"Missing requirements/evidence boundary: {row['id']}")
    if not set(paths) <= expected or any(t not in tracked or not t.startswith(("kappa/tests/", "tests/")) for t in tests):
        raise SystemExit(f"Unknown code or test reference: {row['id']}")
    if row["status"] not in {"executable_demo_local", "partial", "not_demonstrated"}:
        raise SystemExit(f"Invalid functional status: {row['id']}")
    if row["status"] == "executable_demo_local" and (not paths or not tests):
        raise SystemExit(f"No candidate functional evidence: {row['id']}")
print(f"Historical functional registry: {len(modules)} entries; mapped labels {dict(sorted(Counter(r['status'] for r in modules).items()))}")
print("Reconstructed historical requirements pending owner review. Registry check is structural, not functional/field validation.")
