# Sprint 04 — TerraNode module validation
Date: 2026-12-20. Baseline: `63a49172228720937b599ffea1b103d7757bf0b5`. Branch: `terra-render-staging` only. No deployment, external API operation, or production/field validation.

## Acceptance boundaries
The historical project plan defines 42 intended functions in 12 areas, **not** 42 implemented modules. The original Git tree had no canonical 42-item requirements registry. After the first Sprint 04 commit, historical user-conversation excerpts dated 31 August 2026 (23:57 UTC) yielded all M01–M42 names, groups and summarized functions. The new [functional registry](terranode-functional-registry.tsv) transcribes those recovered names and paraphrases the requirements; it is a reconstructed working baseline pending owner review, not a byte-identical original manifest. It includes a row-by-row code/test mapping and explicit remaining acceptance criterion. Do not equate 42 TS/JS files or the regression count with 42 functions.
The actual repository inventory is [terranode-runtime-inventory.tsv](terranode-runtime-inventory.tsv). It contains all 59 tracked app/components/hooks/kappa/lib runtime-near sources after excluding tests and Python package initializers. 42 are TS/TSX/JS and 17 Python. This filter is comparable to the prior file audit (55 files), not a module-design baseline.
Each row classifies a source's *candidate evidence*: targeted behavioral tests on a particular implemented path (may be limited to a stub/denial), indirect behavior, static content/existence, compile-only type declarations, or no targeted test. Build success is not a browser interaction or physical validation. Test source references are not pass results; consult the exact GitHub Actions run at the reviewed commit. With this sprint's changes the classification counts are targeted=26, static_only=4, no_target=22, indirect=5, compile_only=2. Counts are files, not tests or functional-module completion. No external provider tests are permitted.
`python tools/check_runtime_inventory.py` gates inventory drift and validates test references against the Git index. It does not certify implementation or test adequacy.

## Functional mapping (42 individual IDs)
- **5 executable in demo/local scope:** M29, M30, M33, M34, M38. M33 evidence is local HTTP SSE, not browser interaction or live sensors; M38 local append/readback, not immutable storage.
- **7 partial:** M02, M04, M05, M24, M28, M36, M37. Related logic is not a full acceptance case.
- **30 not demonstrated:** no adequate implementation of the stated requirement found in this reviewed repository. Adjacent code links are not implementation evidence.
The labels are audit judgments, not a count of physical or production-ready modules. Tests must pass at the exact reviewed commit before using the executable labels. The historical 3/6/33 count is not treated as an independently reproduced baseline.

## Crosswalk of the documented functional areas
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
* Additional local audit endpoint and anomaly rule tests exercise two previously weak paths. CI records named Python test cases in its log and checks both the reconstructed functional registry and the inventory, in addition to the prior full Node/Python suite, build, smoke, and security gates.

## Remaining gate
Confirm the reconstructed M01–M42 definition against the original owner-approved specification; flesh out per-module input/output contracts and failure policies before implementing remaining modules. The next software validation priority is M02 schema/quality and M06/M07 mass-flow and thermal power, then M08 and an offline physical balance. The next physical validation gate is a measured, calibrated interval through the energy balance, with source and uncertainty documented. Until then every demo is synthetic; no production readiness, certification, or emissions claim.
