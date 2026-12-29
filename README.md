# hoval-toptronic-t-esphome

Liest eine Hoval-Wärmepumpe mit Regler **TopTronic T** über den Debug-Port an der Reglerfront aus und bringt die Werte per ESPHome in Home Assistant. **Nur lesend**, zum Regler wird nichts gesendet.

> **Status: experimentell.** Das Projekt ist an genau einer Anlage erprobt. Es ist kein Hoval-Produkt und steht in keiner Verbindung zu Hoval. Hoval und TopTronic sind Marken ihrer Inhaber.

![Geöffnete Klappe rechts neben dem Display mit dem 6-poligen Debug-Port](docs/bilder/debug-port.jpg)

## Was funktioniert

| Teil | Status |
|---|---|
| Protokoll-Decoder als ESPHome-Komponente `hoval_t2` | läuft |
| Anschluss mit Spannungsteiler an Pin 3 (AtomS3 Lite) | läuft |
| Mitschneiden am Laptop mit `tools/hoval_dump.py` | läuft |
| Adapterplatine V1 mit Optokopplern | nur entworfen, **noch nicht gebaut** |
| Schreiben bzw. Steuern | nicht vorgesehen |

Ausgelesen werden unter anderem Außentemperatur, Warmwasser, Rücklauf (Zuordnung unsicher), Sollwerte, Verdichterstatus, Betriebsstunden, Starts, Warmwasserladung, Freigabe des Heizkreises und die Schaltzeiten des aktuellen Tages. Die Vorlauf-Isttemperatur, die Sole-Temperaturen und Störungen wurden im Datenstrom bisher nicht gefunden. Details stehen in [docs/protokoll.md](docs/protokoll.md).

## Unterstützte Geräte

- **Erprobt:** Hoval Thermalia DV (8) mit Regler TopTronic-T V3.x/NWP
- **Vielleicht:** andere TopTronic-T-Regler mit demselben 6-poligen Port. Die Bedeutung der Werte kann abweichen.
- **Nicht geeignet:** TopTronic E (anderes System mit CAN-Bus)

Für EBV Theta gibt es [phiresky/ebv-theta-to-mqtt](https://github.com/phiresky/ebv-theta-to-mqtt).

## Sicherheit

- Nur die Klappe an der Front öffnen. Im Gehäuse und im Schaltkasten liegen **230 V und 400 V** an.
- Der Port arbeitet mit **5 V**. Ein ESP32 verträgt das nicht, also immer Spannungsteiler oder Adapterplatine verwenden.
- **Pin 1 (5 V) frei lassen.** Den ESP über ein eigenes USB-Netzteil versorgen.
- Vor dem Anschließen selbst nachmessen, die Belegung kann bei anderen Geräten abweichen. Vorlage: [docs/messprotokoll-debug-port.html](docs/messprotokoll-debug-port.html)
- Der Spannungsteiler trennt nicht galvanisch: Regler und ESP teilen sich die Masse.

Nachbau und Betrieb erfolgen **auf eigene Gefahr**. Schäden an der Anlage und der Verlust von Garantieansprüchen sind möglich.

## Schnellstart

**1. Verdrahten.** Pins von links gezählt, Blick auf die Front:

| Port | Verbindung zum AtomS3 Lite |
|---|---|
| Pin 3 (Regler sendet) | über 10 kΩ an G1 (GPIO1), von G1 über 20–22 kΩ nach GND |
| Pin 4 (GND) | GND |
| alle anderen | frei lassen |

Schaltpläne: [hardware/verdrahtung-debug-port.html](hardware/verdrahtung-debug-port.html). GitHub zeigt HTML nur als Quelltext an, die Datei daher herunterladen und im Browser öffnen.

**2. Flashen.** Im Projektordner:

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp esphome/secrets.example.yaml esphome/secrets.yaml   # danach ausfüllen
.venv/bin/esphome run esphome/hoval-wp.yaml
```

**3. Einbinden.** Home Assistant findet das Gerät „Hoval WP“ über die ESPHome-Integration. Als Schlüssel den `api_key` aus `secrets.yaml` eingeben.

**Optional: Rohdaten über WLAN.** Zum Mitschneiden ohne Kabel kann der ESP die Rohdaten auf Port 6638 bereitstellen, unverschlüsselt und für jeden im LAN lesbar. Dazu in `esphome/hoval-wp.yaml` bei allen Zeilen mit `#RAW ` diesen Anfang entfernen:

```sh
sed -i.bak 's/^#RAW //' esphome/hoval-wp.yaml
```

Die dafür verwendete Komponente `stream_server` nutzt eine Funktion, die ESPHome mit Version 2027.2 entfernt (Stand Dezember 2026).

## Werkzeuge

```sh
.venv/bin/python tools/hoval_dump.py --selftest
.venv/bin/python tools/hoval_dump.py --replay samples/zyklisch-15s.bin   # ohne Hardware
.venv/bin/python tools/hoval_dump.py                                     # USB-UART-Adapter, 5-V-Pegel
.venv/bin/python tools/hoval_dump.py --port socket://hoval-wp.local:6638 # über den ESP, Rohdaten-Brücke nötig
.venv/bin/python tools/hoval_api_states.py 60                            # Sensorwerte ohne Home Assistant
```

Eigene Mitschnitte landen in `dumps/` und werden von Git ignoriert. Sie zeigen Heiz- und Tagesrhythmus, also vor dem Teilen überlegen.

## Adapterplatine V1

Lochraster-Stick mit zwei Optokopplern H11L1, der Regler und ESP galvanisch trennt. Bauplan: [hardware/adapter-lochraster.html](hardware/adapter-lochraster.html), Schaltplan: [PDF](hardware/hoval-adapter/hoval-adapter.pdf) und KiCad 10.

Vor dem Bau den Vortest im Bauplan machen. Das Signal ist mit der Platine invertiert, `rx_pin` braucht dann `inverted: true`.

Der KiCad-Schaltplan wird von `tools/gen_kicad_sch.py` erzeugt, Änderungen gehören dorthin. `tools/check_kicad_vs_layout.py` vergleicht ihn mit dem Lochraster-Layout.

## Mitmachen

Hilfreich sind vor allem Mitschnitte und Display-Ablesungen von anderen TopTronic-T-Anlagen, bitte mit Reglertyp vom Typenschild, aber ohne Seriennummer.

## Dank

- [phiresky/ebv-theta-to-mqtt](https://github.com/phiresky/ebv-theta-to-mqtt) hat den Debug-Port und das Rahmenformat beim EBV Theta beschrieben. Ohne diese Vorarbeit gäbe es dieses Projekt nicht.
- [bogeyman/gamma](https://github.com/bogeyman/gamma/wiki) und [rgrr/TopTronic23S](https://github.com/rgrr/TopTronic23S) für Vorarbeiten an verwandten Reglern
- [oxan/esphome-stream-server](https://github.com/oxan/esphome-stream-server) für die WLAN-Seriell-Brücke

## Lizenz

- Code und Dokumentation: [MIT](LICENSE)
- Hardware, also alles unter `hardware/`: [CERN-OHL-P v2](hardware/LICENSE)
