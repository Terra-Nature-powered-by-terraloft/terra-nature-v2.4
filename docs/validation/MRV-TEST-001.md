# MRV-TEST-001 — electrical net energy

Synthetic reference case, not an operational MRV measurement or field performance result.
Scope: electrical gross generation minus own electrical consumption within the same interval.
Inputs: 120 kW gross, 20 kW auxiliary, 15 minutes. Both powers are interval means.
Expected output: 100 kW net and 25 kWh net. Timestamps are explicit UTC interval bounds.
The historical specification did not define metrological uncertainty or a numerical tolerance.
This unit test uses an exact Decimal comparison for the synthetic reference; it does not prescribe a physical measurement tolerance.
Missing/non-finite values and invalid timestamps fail closed. Negative net energy is retained as net consumption.
Implementation: kappa/services/net_energy.py; tests: kappa/tests/test_mrv_001.py.
Run locally: python -m pytest kappa/tests/test_mrv_001.py -q
No live sensor connection, calibrated meter, uncertainty budget, data persistence, or external timestamp proof is asserted.
No automatic CO2 credit or regulatory MRV determination follows.
