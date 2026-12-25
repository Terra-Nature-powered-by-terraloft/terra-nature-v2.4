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

## M10-TEST-002 · FlexGeo-Laborreferenz

Auswertung vom 25. Dezember 2026. Der [FlexGeo-Originaldatensatz v1](https://doi.org/10.5281/zenodo.20830203) von Kaufmann et al. (CC BY 4.0) enthält 102.878 Messzeilen vom 25. bis 30. September 2024. Dateiprüfsumme gemäß Zenodo `426bfb86b6a52695020a23163f88d3fb` (MD5 zur Identitätsprüfung). Die Zeitstempel im Export enthalten keine Zeitzone. Die folgende Auswahl ist eine eigene Auswertung der Messdaten.

### Messstellen und Berechnung

| Größe | Kanal und Umrechnung |
|---|---|
| Heißer Eintritt, heißer Austritt | `T11[°C]`, `T12[°C]` am Verdampfer |
| Kühlwassereintritt | `T43[°C]` am Kondensator, für den M08-Eintrittsgrenzwert |
| Heizwasser-Massenstrom | `FR1[gps]` geteilt durch 1000. Das Fließbild und Tabelle 2 beschreiben den induktiven Volumenstromsensor. Für den Export wird die Spalteneinheit g/s verwendet und mit den Versuchsgruppen 0,5/1,0/1,5 kg/s plausibilisiert. |
| Übertragene Wärme | Pro Zeile `(FR1 / 1000) × 4,20 × (T11 − T12)` in kW. 4,20 kJ/(kg·K) ist die angenäherte Wärmekapazität des flüssigen Heizwassers. Die Nennleistung der Heizquelle und der prozentuale Heizleistungswert gehen nicht in die Rechnung ein. |
| Bruttoerzeugung, Pumpenbedarf | `-Active power Comp/Exp / 1000` für den Generatorbetrieb, `Active power WF-Pump / 1000` als positiver Bedarf in kW |
| Zyklusnetto und Bruttowirkungsgrad | `Mittel(Brutto) − Mittel(Pumpenbedarf)` und `Mittel(Brutto) / Mittel(übertragene Wärme)`. Die elektrische Leistung externer Heiz- und Kühlwasserpumpen ist in dieser CSV-Bilanz nicht erfasst. |

Messstellen und Bilanzgrenzen sind im [Fachartikel von Kaufmann et al., Abb. 2, Tab. 1–3 und Gl. 14–15](https://doi.org/10.1016/j.applthermaleng.2025.128360) sowie im [veröffentlichten Fließbild, Abb. 1](https://flexgeo.eu/wp-content/uploads/2025.09_Zabienski-et-al_ORC2025_REV.pdf) dokumentiert. Die Vorzeichenrichtung wird anhand der negativ aufgezeichneten Generator-Wirkleistung und des positiven Pumpenbezugs angewendet. Gl. 15 der Publikation ändert den Wärmebezug auf theoretisch verfügbare Quellenwärme. Ihre Kennzahl enthält dadurch keinen zusätzlichen Abzug für externe Verbraucher.

### Auswahl und Vergleich

Die 69 Stationärmarken aus der Kommentarspalte dienen als Anker. Je Marke werden 600 Messzeilen mit durchgehendem Sekundentakt ausgewertet, von Marke minus 300 s bis Marke plus 299 s. Das Fenster muss durchgehend Generatorerzeugung und ausgeschaltete Ölpumpe aufweisen. Die Differenz zwischen 95. und 5. Perzentil ist bei T11/T12/T43 auf 1,5/2,0/3,0 K, bei p22 und p25 auf jeweils 0,30 bar, bei FR1 auf 5 % des Fenstermittels, bei der Arbeitsfluidpumpendrehzahl auf 5 U/min und bei der Bruttoleistung auf 30 % des Fenstermittels begrenzt. Diese selbst gewählte Vorauswahl liefert 17 Fenster. Sie bildet die Zeitfenster der Publikation nicht exakt nach. Die resultierenden Spannen betragen 46,24–95,65 kW Wärme, 1,40–5,56 kW Bruttoerzeugung, 0,287–0,622 kW Pumpenbedarf und 1,04–4,98 kW Zyklusnetto.

Die drei Fenster mit T11 von 109–111 °C, T43 von 36–38 °C, p22 von 6,85–7,15 bar, p25 von 2,40–2,65 bar und Arbeitsfluidpumpendrehzahl von 455–465 U/min bilden die Versuchsreihe. Die Heizwasserströme an den drei Messtagen unterscheiden sich. Die beiden äußeren Wärmelasten definieren die Kennlinie. Der mittlere Punkt wird ausschließlich geprüft.

| Stationärmarke im CSV | Heizwasser kg/s | Wärme kW | Brutto kW | Pumpe kW | Zyklusnetto kW | Verwendung |
|---|---:|---:|---:|---:|---:|---|
| 2024-09-25 10:47:04.243 | 0,50214 | 47,94175 | 1,90654 | 0,29594 | 1,61060 | Untere Stützstelle |
| 2024-09-26 10:01:31.550 | 1,00934 | 52,28185 | 1,89917 | 0,29711 | 1,60206 | Zurückgehaltener Prüfpunkt |
| 2024-09-27 10:05:59.906 | 1,50775 | 57,88834 | 1,95003 | 0,30598 | 1,64405 | Obere Stützstelle |

M10 liefert am Prüfpunkt 1,94039 kW brutto und nach Abzug der zeitgleichen Arbeitsfluidpumpenleistung 1,64328 kW Zyklusnetto. Die Nettodifferenz zu den Messkanälen beträgt +0,04122 kW beziehungsweise +2,57 %. Die Regressionsschwelle von 0,05 kW gilt nur für diese Testreferenz. Sie stellt keine Angabe zur Messunsicherheit oder Modellgenauigkeit an anderen Betriebspunkten dar.

Ein Gegencheck bei rund 0,50 kg/s und gleichem Temperaturniveau sowie gleicher Pumpendrehzahl, aber p22 von rund 7, 8 und 9 bar, ergibt am zurückgehaltenen 8-bar-Punkt 1,545 kW statt 1,626 kW Zyklusnetto (−0,081 kW, −4,98 %). Dieser Befund begrenzt die Aussagekraft einer Kennlinie allein über der Wärmelast ohne Kontrolle des Druckbereichs.

Der Test ist eine Laborreferenz für die Rechenlogik. Eine Freigabe für Höver oder eine andere Anlage erfordert die gerätespezifische Kennlinie im relevanten Betriebsbereich und zeitgleiche Messwerte für sämtliche Verbraucher innerhalb der jeweiligen Anlagenbilanz.
