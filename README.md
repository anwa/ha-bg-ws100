# B+G E-Tech WS100 für Home Assistant

Liest Wechselstromzähler der Serie B+G E-Tech WS100 (z. B. WS100-1943) über
einen Modbus-TCP-Wandler aus. Eingerichtet wird alles in der Oberfläche, ohne
YAML. Die Integration nutzt die gemeinsamen Modbus-Verbindungen von Home
Assistant: Alle Zähler an einem Wandler teilen sich eine Verbindung.

Inoffizielles Projekt, nicht mit B+G E-Tech verbunden.

## Voraussetzungen

- Home Assistant 2026.12 oder neuer
- Zähler mit RS485 und Protokoll Modbus, jeder mit eigener Modbus-Adresse
- Wandler von RS485 auf Modbus TCP (z. B. Waveshare). Baudrate und Parität
  stellt man am Wandler ein, passend zum Zähler. Direkt angeschlossene
  serielle Adapter und „RTU over TCP“ werden nicht unterstützt.

## Installation

**HACS:** ⋮ → *Benutzerdefinierte Repositories* →
`https://github.com/anwa/ha-bg-ws100`, Typ *Integration*, dann installieren
und Home Assistant neu starten.

**Von Hand:** Den Ordner `custom_components/bg_ws100` nach `<config>/custom_components/`
kopieren und Home Assistant neu starten.

## Einrichtung

*Einstellungen → Geräte & Dienste → Integration hinzufügen → B+G E-Tech WS100*

Je Zähler einen Eintrag anlegen: Name, Host und Port des Wandlers und
Modbus-Adresse. Ab dem zweiten Zähler sind Wandler und nächste Adresse schon
ausgefüllt. Erkannt wird ein Zähler an seiner Seriennummer.

- **Neu konfigurieren** ändert Host, Port oder Modbus-Adresse.
- **Konfigurieren** ändert das Abfrageintervall (5 s, möglich 2 bis 300 s).

**Umstieg von YAML:** Ein Hub in der YAML-Konfiguration hat eine eigene
Verbindung und teilt sie nicht. Am besten alle Geräte eines Wandlers
zusammen umstellen und den Hub dann aus der YAML-Datei entfernen.

## Sensoren

| Sensor | Ab Werk aktiv | Abfrage |
|---|---|---|
| Spannung, Strom, Wirkleistung | ja | jedes Intervall |
| Scheinleistung, Blindleistung, Frequenz, Leistungsfaktor | nein | jedes Intervall |
| Energie Bezug, Energie Einspeisung | ja | 60 s |
| Energie gesamt | nein | 60 s |
| Blindenergie Bezug, Einspeisung, gesamt | nein | 60 s |
| Mittlere Leistung Bezug und Einspeisung, je mit Höchstwert | nein | 60 s |

„Energie gesamt“ hängt von der Einstellung am Zähler ab (nur Bezug, nur
Einspeisung, Summe oder Differenz). Für das Energie-Dashboard sind „Energie
Bezug“ und „Energie Einspeisung“ richtig. Tarifzählwerke (T1 bis T4) werden
nicht ausgelesen.

## Verhalten bei Störungen

- Eine verlorene Antwort wird sofort einmal nachgefragt.
- Schlagen Abfragen fehl, bleiben die letzten Werte bis zu zwei Abfragen
  stehen, ab der dritten sind die Sensoren nicht verfügbar.
- Antwortet unter der Adresse ein Zähler mit anderer Seriennummer, startet der
  Eintrag nicht. So vermischen sich nach einem Zählertausch keine Verläufe.
- Die Integration liest nur. Sie schreibt nie auf den Zähler.

## Entwicklung

Die Register stammen aus dem [Handbuch der WS100-Serie](https://data.xn--stromzhler-v5a.eu/manuals/bg_ws100serie_de.pdf).
Die Tests starten einen echten Home-Assistant-Kern gegen einen nachgebauten
Modbus-Wandler (Python 3.14):

```
pip install -r requirements-test.txt
pytest
```
