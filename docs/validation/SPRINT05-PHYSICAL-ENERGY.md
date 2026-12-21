# Sprint 05 · TerraNode Physical Energy Engine

Staging-Basis `7acb7126e7d465ee38be308801ac68d0f06f6d38`. Die Berechnung läuft lokal auf expliziten Eingaben für einen stationären Gasstrom. Beispiele und Tests verwenden synthetische Daten.

| Modul | Vertrag | Eingaben und Ausgabe |
|---|---|---|
| M06 Mass Flow Resolver | `resolve_mass_flow` | Volumenstrom in m³/s und Dichte in kg/m³ am gleichen Zustand. `actual` verwendet den Betriebszustand. `normal` verlangt zusätzlich einen expliziten Referenzzustand. Ausgabe in kg/s sowie Betriebsvolumenstrom und Betriebsdichte. |
| M07 Thermal Power Engine | `calculate_thermal_power` | Massenstrom in kg/s, Ein-/Austritt in K und cp in kJ/(kg·K). Ausgabe als spezifischer Enthalpieabfall in kJ/kg und sensible Wärmeleistung in kW. |
| M08 Carnot Limiter | `carnot_limit` | Heiße und kalte Reservoirtemperatur in K. Der optionale angenommene Wirkungsgrad und die Obergrenze sind dimensionslose Anteile. Eine Überschreitung führt zu `ValueError`. |

## Rechenweg und Modellgrenzen

- **M06** nutzt ṁ = V̇ · ρ auf gleicher Bezugsbasis. Für dasselbe Gas bei gleicher Zusammensetzung und Feuchtebasis gilt V̇a / V̇r = (Ta/Tr) · (pr/pa) · (Za/Zr), wobei `a` den Betriebszustand und `r` den Bezugszustand bezeichnet. Druck ist absolut in Pa. Der Aufrufer liefert Z für jeden benötigten Zustand und die Dichte am Mess- oder Bezugszustand. Volumenstrom in m³/h erst durch 3600 teilen. [NASA Glenn · Gaszustand](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/equation-of-state/) · [Purdue · Kompressibilitätsfaktor](https://engineering.purdue.edu/CFDLAB/class/me200/filesFall2010/me200_notes_f10_week6.pdf#page=3)
- **M07** integriert cp(T) vom Austritt bis zum Eintritt und multipliziert mit ṁ. Ein Skalar beschreibt konstantes cp. Eine Tabelle wird stückweise linear interpoliert und muss den gesamten Kühlbereich abdecken. Das Modell gilt für sensible Abkühlung eines einphasigen Stroms bei näherungsweise konstantem Druck und konstanter Zusammensetzung. Für Kondensation, Feuchtewechsel oder erhebliche Druckänderung braucht die Rechnung passende Zustandsenthalpien. [NIST Chemistry WebBook · Wärmekapazität und Enthalpie](https://webbook.nist.gov/chemistry/guide/)
- **M08** verwendet η ≤ 1 − T_kalt/T_heiß für zwei Reservoirs. In `evaluate_energy_stream` ist die heiße Temperatur der Gaseintritt. Die ausgegebene Eintrittsgrenze ist ein Plausibilitätsfilter. Ein abkühlender Strom durchläuft verschiedene Temperaturen. Für elektrische Leistung braucht die Kaskade daher eigene Wärmetauscher-, Reservoir- und Konversionsmodelle. [OpenStax · Carnot-Gleichung](https://openstax.org/books/university-physics-volume-2/pages/4-key-equations)

## Synthetischer Referenzlauf

```python
from kappa.services.physical_energy import (
    GasState, SpecificHeatPoint, VolumeFlow, evaluate_energy_stream,
)

result = evaluate_energy_stream(
    flow=VolumeFlow(
        volume_flow_m3_s=2,
        density_kg_m3_at_flow_basis=1.2,
        basis='actual',
        operating_state=GasState(temperature_k=400, pressure_pa_absolute=100000,
                                 compressibility_factor=1),
    ),
    outlet_temperature_k=300,
    heat_capacity=(SpecificHeatPoint(300, 1.0), SpecificHeatPoint(350, 1.4),
                   SpecificHeatPoint(400, 1.2)),
    cold_sink_temperature_k=300,
    assumed_efficiency=0.20,
)
```

Die Erwartungswerte sind **2,4 kg/s** sowie **125 kJ/kg** Enthalpieabfall aus 60 + 65 kJ/kg. Daraus folgen **300 kW** sensible Wärmeleistung. 400 K und 300 K ergeben **25 %** Carnot-Obergrenze am Eintritt. Der Test verwirft **30 %**. Die beiden Teilschritte der Abkühlung schließen dieselbe Energiebilanz wie das Gesamtintervall.

## Reproduktion und Anlagendaten

`python -m unittest kappa.tests.test_physical_energy -v` führt die gezielten Tests ab Repository-Wurzel aus. Die GitHub-CI erfasst sie zusätzlich in der Python-Regression. MRV-TEST-001 bleibt der eigenständige Test der elektrischen Nettoenergie.

Für eine Standortrechnung sind zeitgleicher Durchfluss mit Bezugsbedingungen, Druck absolut, Ein-/Austrittstemperatur, Zusammensetzung und Feuchte, eine belegte cp-Kurve sowie die Temperatur der vorgesehenen Wärmesenke erforderlich. Auskühlgrenze, Taupunkt, zulässigen Druckverlust und vorhandene Wärmenutzung an der konkreten Einbaustelle separat bestätigen. An der Anlage sind Messunsicherheiten und die übertragene Wärmeleistung über eine Gegenbilanz zu prüfen.
