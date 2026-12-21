# Sprint 06 · M10 ORC Conversion Model

Staging-Basis `8a881ec4df636a77e69f423c69d0e5f711b49f79`. `calculate_orc_power` berechnet einen stationären Betriebspunkt. Die vorliegende Referenzrechnung verwendet synthetische Eingaben.

| Eingabe | Vertrag |
|---|---|
| `absorbed_heat_kw` | Tatsächlich an den ORC übertragene Wärmeleistung in kW am thermischen Bilanzpunkt. Sie stammt beispielsweise aus zeitgleichen Messungen im Sekundärkreis am ORC. M07 bewertet das vorgelagerte sensible Wärmeangebot. |
| `curve` | Bruttoelektrische Wirkungsgradpunkte als Anteile zwischen 0 und 1 über der übertragenen Wärmeleistung. Gerätekennung, Quellenverweis, Evidenzart und gültige Temperaturbereiche sind Pflichtangaben. Der Quellenverweis soll Dokument, Revision und Fundstelle oder Messreihe eindeutig benennen. |
| `hot_inlet_k`, `cold_inlet_k` | Temperaturen an den für die Kennlinie definierten heißen und kalten Eintrittspunkten in K. |
| `auxiliary_electric_kw` | Zeitgleiche elektrische Hilfsleistung am gewählten Bilanzpunkt, beispielsweise für Pumpen, Kühlung, Steuerung und zusätzliche Ventilatorleistung, soweit sie innerhalb der Bilanzgrenze liegen. |

Zwischen zwei Stützstellen interpoliert M10 linear. Bei Wärme oder Temperaturen außerhalb des angegebenen Gültigkeitsbereichs bricht die Berechnung ab. Kennlinien auf Nettobasis werden abgewiesen, damit Hilfsleistung nur einmal abgezogen wird. M08 prüft alle Stützstellen bei der niedrigsten heißen und höchsten kalten Eintrittstemperatur des angegebenen Bands sowie den berechneten Betriebspunkt. Breitere Betriebsbereiche mit temperaturabhängiger Leistung erfordern jeweils passende Kennlinien.

Die Eingabe `manufacturer`, `measured` oder `synthetic` wird zusammen mit der Quellenreferenz im Ergebnis weitergegeben. Der Rechenkern prüft Pflichtangaben und Plausibilität. Prüfung und Freigabe des Quelldokuments und seiner Anwendbarkeit erfolgen bei der Datenübernahme.

## Bilanz und Referenztest M10-TEST-001

- 200 kW übertragene Wärme liegen zwischen den Stützstellen (100 kW, 8 %) und (300 kW, 12 %). Die Interpolation ergibt 10 % brutto und damit **20 kW elektrisch brutto**.
- Bei **3 kW Hilfsleistung** verbleiben **17 kW elektrisch netto**. Ein negativer Nettowert bleibt als Strombezug erhalten.
- Die thermische Bilanzrestgröße aus eingetragener Wärme abzüglich Bruttostrom beträgt **180 kW**. Für eine nutzbare Restwärmemenge fehlen Kondensator- und Verlustbilanz, Temperaturniveau und geeignete Wärmesenke. Elektrische Hilfsarbeit ist in der Restgröße aus der eingetragenen Wärme nicht enthalten.
- Bei 15 Minuten konstantem Betrieb ergibt die bestehende MRV-Rechnung **4,25 kWh elektrisch netto**. Bei variablen Betriebsbedingungen muss die Berechnung mit zeitlich passenden Wärme-, Temperatur- und Hilfsleistungswerten erfolgen.

```python
from kappa.services.orc_conversion import (
    InletTemperatureRange, OrcCurvePoint, OrcEfficiencyCurve, calculate_orc_power,
)

curve = OrcEfficiencyCurve(
    equipment_id='synthetic-orc-01',
    source_reference='M10-TEST-001 v1 synthetic design fixture',
    evidence='synthetic',
    efficiency_basis='gross_electric',
    hot_inlet=InletTemperatureRange(390, 410),
    cold_inlet=InletTemperatureRange(295, 305),
    points=(OrcCurvePoint(100, 0.08), OrcCurvePoint(300, 0.12)),
)
result = calculate_orc_power(
    absorbed_heat_kw=200, auxiliary_electric_kw=3,
    hot_inlet_k=400, cold_inlet_k=300, curve=curve,
)
```

`python -m unittest kappa.tests.test_orc_conversion -v` prüft die Bilanz, Teillastinterpolation, Grenzen, Quellenangaben und den Anschluss an die elektrische MRV-Rechnung. Die vollständige Python-Regression erfasst diese Tests automatisch.

Für eine Standortrechnung sind eine freigegebene, auf das Gerät und die Betriebsbedingungen bezogene Bruttokennlinie, die gemessene Sekundärkreiswärme und der zeitgleiche elektrische Hilfsverbrauch erforderlich. Der publizierte Messaufbau in Peris et al. (2015) verdeutlicht die getrennte Erfassung von Generatorleistung, Pumpenbedarf und eingespeister Leistung. [Experimentelle ORC-Studie, Abschnitt 2.4 und Gleichungen 4–6](http://hdl.handle.net/10251/67737)
