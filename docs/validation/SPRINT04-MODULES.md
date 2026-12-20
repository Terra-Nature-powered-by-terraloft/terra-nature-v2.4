# Sprint 04 — TerraNode module validation
Date: 2026-12-20. Baseline: `63a49172228720937b599ffea1b103d7757bf0b5`. Branch: `terra-render-staging` only. No deployment, external API operation, or production/field validation.

## Acceptance boundaries
The historical project plan defines 42 intended functions in 12 areas, **not** 42 implemented modules. The reviewed Git tree has no canonical 42-item requirements registry; historical architecture documents identify the areas but do not provide all 42 unique IDs and acceptance contracts. The original functional registry remains an open input. Do not construct names by dividing 42 into groups, or equate 42 TS/JS files or 296 regression tests with 42 functions.
The actual repository inventory is [terranode-runtime-inventory.tsv](terranode-runtime-inventory.tsv). It contains all 59 tracked app/components/hooks/kappa/lib runtime-near sources after excluding tests and Python package initializers. 42 are TS/TSX/JS and 17 Python. This filter is comparable to the prior file audit (55 files), not a module-design baseline.
Each row classifies a source's *candidate evidence*: targeted behavioral tests on a particular implemented path (may be limited to a stub/denial), indirect behavior, static content/existence, compile-only type declarations, or no targeted test. Build success is not a browser interaction or physical validation. Test source references are not pass results; consult the exact GitHub Actions run at the reviewed commit. With this sprint's changes the classification counts are targeted=26, static_only=4, no_target=22, indirect=5, compile_only=2. Counts are files, not tests or functional-module completion. No external provider tests are permitted.
`python tools/check_runtime_inventory.py` gates inventory drift and validates test references against the Git index. It does not certify implementation or test adequacy.

## Crosswalk of the documented functional areas (not 42 individual IDs)
| Target area | Code evidence and scope | Remaining acceptance gap |
|---|---|---|
| Sensorik & Daten | `lib/mock.ts`, `app/api/metrics/route.ts`, `app/api/stream/route.ts` synthetic data only | Real device IDs, units, calibration, timestamps, quality/missing readings and ingestion |
| Energieanalyse | `kappa/services/net_energy.py`, MRV-TEST-001, Sprint04 signed/split/subsecond/DST tests | Physical energy balance, heat flow, meter uncertainty, real interval coverage |
| ORC/TEG-Berechnung | No dedicated thermodynamic solver found; knowledge text is not solver | Input validity, enthalpy, verified gross/net power, measured validation |
| Laststeuerung | No controller or actuator path found | Offline plant model, limits and fail-safe before HIL; no plant commands |
| Wärmerückführung | Synthetic heat values only; no thermal balance | Confirm sink, heat meter, loss and load profile |
| CO₂-Bilanzierung | Demo bridge arithmetic (unverified) and text heuristics; no emissions inventory | Counterfactual, baseline/factors, boundaries and uncertainty; no credits |
| KI-Prognose | Kappa assistant/validator, mock and optional API paths, not a predictive model | Dated data, model/validation split, baseline forecast and error metric |
| Standortbewertung | No dedicated site scoring or site API found in reviewed tree | Versioned site input, objective, criteria, verified data |
| Nachweis & Audit | `lib/demo-proof.ts` and `kappa/utils/audit.py`; test hash recomputation, signed arithmetic, local append behavior | Provenance, calibrated input, real signature/anchor, durable tamper evidence; no regulatory MRV |
| Dashboard & API | Next pages/HTTP routes and FastAPI guard; local smoke tests | Browser interaction, device integration, user roles; Kappa stays quarantined |
| Sicherheit | JWT, production-denial, input guard, locked dependency audits | Production auth/tenant isolation, threat model, security review (no production access) |
| Wirtschaftlichkeit | Kappa project financial metadata and advisory modes; not a techno-economic solver | CAPEX/OPEX, energy prices, baseline, cash-flow and sensitivity; verified values |

## Sprint-specific changes
* Fixed a minute-boundary/DST risk in synthetic exports by using one UTC epoch-minute reference per export. Tests assert 1440 unique consecutive records and independently recompute every demo hash.
* Hardened the dormant demo metrics bridge against invalid/nonfinite inputs, zero denominator, mixed-device trends and incorrect unchanged trend labels. A demo ratio is explicitly not plant efficiency or CO2 verification; no Kappa activation.
* Added strict offline regression cases for signed net energy, partition/additivity, real elapsed time and local audit append/persistence. Existing MRV-TEST-001 remains unchanged.
* CI records named Python test cases in its log and checks the inventory, in addition to the prior full Node/Python suite, build, smoke, and security gates.

## Remaining gate
Obtain/approve the authoritative 42-function definition (unique ID, required inputs, units, outputs, failure policy, test and source). Import it separately and perform a requirement-by-requirement match. No functional completion percentage is asserted before then. The next physical validation gate is a measured, calibrated interval through the energy balance, with source and uncertainty documented. Until then every demo is synthetic; no production readiness, certification, or emissions claim.
