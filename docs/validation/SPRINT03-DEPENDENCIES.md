# Sprint 03 dependency baseline

Source: successful GitHub Actions run 50616458188 on commit 3b4f75aa58d7b93189d2ea53604379701a8b5996.

Imported artifacts (exact bytes):
- package-lock.json, SHA-256 4da8cc29cdb531f93e747eb108d50fe1a719c971c3b876e37ef605ea9f890abf
- kappa/requirements-ci.lock.txt, SHA-256 e8e3e97cde2d6996cc803f8f985f26c9ddf7144206a8e95e5c813ae5120769e5

Python CI lock is a Linux/Python 3.11 environment snapshot, including audit and test dependencies. Setuptools 84.2.1 is explicitly installed because pip freeze omits it on Python 3.11. This is a version lock, not a hash-locked Python supply chain. Frontend uses npm ci without modifying the lock. Security audits are not waived and reflect advisory data at execution time.

The original run reported 14 Node tests, 282 Python tests including 19 MRV tests, successful production build and HTTP smoke test, zero npm and Python audit findings. The locked environment requires a new successful run before final acceptance. No claim of physical plant measurement, complete 42-module validation or production deployment is made.

The isolated venv initially exposed 12 audit entries for its bundled pip 24.0. CI now pins pip 26.2.0 as recommended by that audit; a fresh audit must confirm resolution.
