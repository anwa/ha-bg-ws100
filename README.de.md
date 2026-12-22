# B+G E-Tech WS100 für Home Assistant

[English](https://github.com/anwa/ha-bg-ws100/blob/main/README.md) | **Deutsch**

Liest einphasige Stromzähler der Reihe B+G E-Tech WS100 (z. B. WS100-1943)
über einen Modbus-TCP-Wandler aus. Eingerichtet wird alles in der Oberfläche,
YAML ist nicht nötig. Die Integration nutzt die gemeinsamen
Modbus-Verbindungen von Home Assistant: Alle Zähler an einem Wandler teilen
sich eine Verbindung.

Dies ist ein inoffizielles Projekt ohne Verbindung zu B+G E-Tech.

## Voraussetzungen

- Home Assistant 2026.12 oder neuer
- Zähler mit RS485, eingestellt auf das Modbus-Protokoll, jeder mit eigener
  Modbus-Adresse
- Ein Wandler von RS485 auf Modbus TCP (z. B. von Waveshare). Baudrate und
  Parität werden am Wandler eingestellt und müssen zum Zähler passen. Direkt
  angeschlossene serielle Adapter und „RTU over TCP“ werden nicht unterstützt.

## Installation

**Marketplace:** *Einstellungen → Marketplace* öffnen, oben rechts das
Hinzufügen per Link wählen (englisch *Add from link*) und
`https://github.com/anwa/ha-bg-ws100` eintragen. Danach das Projekt in der
Liste öffnen und installieren.

**Von Hand:** Den Ordner `custom_components/bg_ws100` nach
`<config>/custom_components/` kopieren und Home Assistant neu starten.

## Einrichtung

*Einstellungen → Geräte & Dienste → Integration hinzufügen → B+G E-Tech WS100*

Je Zähler wird ein Eintrag angelegt: ein Name, Host und Port des Wandlers und
die Modbus-Adresse. Ab dem zweiten Zähler sind der Wandler und die nächste
Adresse schon ausgefüllt. Erkannt wird ein Zähler an seiner Seriennummer.

- **Neu konfigurieren** ändert Host, Port oder Modbus-Adresse.
- **Konfigurieren** ändert das Abfrageintervall (5 s, möglich sind 2 bis
  300 s).

**Umstieg von YAML:** Ein Modbus-Hub in der YAML-Konfiguration hält eine
eigene Verbindung und teilt sie nicht. Am besten alle Geräte an einem Wandler
auf einmal umstellen und danach den Hub aus der YAML-Datei entfernen.

## Sensoren

| Sensor | Ab Werk eingeschaltet | Abfrage |
|---|---|---|
| Spannung, Strom, Leistung | ja | bei jeder Abfrage |
| Scheinleistung, Blindleistung, Frequenz, Leistungsfaktor | nein | bei jeder Abfrage |
| Energie Bezug, Energie Einspeisung | ja | alle 60 s |
| Energie gesamt | nein | alle 60 s |
| Blindenergie Bezug, Einspeisung, gesamt | nein | alle 60 s |
| Mittlere Leistung Bezug und Einspeisung, jeweils mit Höchstwert | nein | alle 60 s |

„Energie gesamt“ hängt von einer Einstellung am Zähler ab (nur Bezug, nur
Einspeisung, Summe oder Differenz). Für das Energie-Dashboard „Energie Bezug“
und „Energie Einspeisung“ verwenden. Die Tarifzähler (T1 bis T4) werden nicht
gelesen.

## Verhalten bei Störungen

- Eine verlorene Antwort wird sofort noch einmal angefragt.
- Schlagen Abfragen fehl, bleiben die letzten Werte bis zu zwei Abfragen lang
  stehen. Ab der dritten sind die Sensoren nicht verfügbar.
- Antwortet an der Adresse ein Zähler mit anderer Seriennummer, startet der
  Eintrag nicht. So vermischen sich nach einem Zählertausch die Verläufe
  zweier Zähler nicht.
- Die Integration liest nur. Sie schreibt nie auf den Zähler.

## Entwicklung

Die Register stammen aus der [Anleitung der WS100-Reihe](https://data.xn--stromzhler-v5a.eu/manuals/bg_ws100serie_de.pdf).
Die Tests starten einen echten Home-Assistant-Kern mit einem nachgebildeten
Modbus-Wandler und brauchen Python 3.14:

```
pip install -r requirements-test.txt
pytest
```

## Lizenz

[MIT](https://github.com/anwa/ha-bg-ws100/blob/main/LICENSE)
