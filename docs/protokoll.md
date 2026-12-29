# Protokoll am Debug-Port der TopTronic T

Ermittelt durch Mitschneiden an einer Hoval Thermalia DV (8) mit Regler TopTronic-T V3.x/NWP, Stand Dezember 2026. Es gibt keine offizielle Dokumentation, alle Zuordnungen stammen aus Beobachtung.

## Port

6-polige Buchsenleiste hinter der Klappe rechts neben dem Display, Pins von links gezählt.

| Pin | Spannung gegen Pin 4 | Bedeutung |
|---|---|---|
| 1 | +4,8 V, ruhig | vermutlich VCC 5 V |
| 2 | 3,6–4,6 V, schwankt | Datenleitung, Funktion unklar |
| 3 | 3,9–4,6 V, schwankt | **TX des Reglers** |
| 4 | 0 V | **GND** |
| 5 | +4,8 V, ruhig | vermutlich RX des Reglers |
| 6 | 0 V | GND |

Schnittstelle: **9600 Baud, 8N1**, 5-V-Pegel. Der Regler sendet ohne Aufforderung etwa alle 200 ms einen Rahmen, im Schnitt 90–100 Byte/s.

## Rahmenformat

```
21 | src | 0a | typ1 typ2 | sub | len | payload[len] | crc_lo crc_hi
```

| Feld | Bedeutung |
|---|---|
| `21` | Startbyte |
| `src` | vermutlich Absenderadresse: meist `0b`, selten `0a` (beim EBV Theta immer `0a`) |
| `0a` | fest |
| `typ1 typ2` | Nachrichtentyp, unten als `typ1typ2` geschrieben. In ESPHome `message_type: 0x1C02` |
| `sub` | `00` bei zyklischen Daten, sonst Parameternummer |
| `len` | Länge der Nutzdaten |
| CRC | CRC-16/KERMIT (Poly 0x1021 reflektiert, Init 0) über alles ab `21`, Little-Endian |

Zum Synchronisieren auf `21 ?? 0a` suchen, per Längenfeld schneiden, CRC prüfen.

## Zugeordnete Werte

Offsets zählen ab Beginn der Nutzdaten. Mehrbyte-Werte sind Little-Endian.

| Typ | Offset | Format | Bedeutung | Sicherheit |
|---|---|---|---|---|
| `1c02` | 0 | i16 × 0,1 °C | Außentemperatur | mit Display bestätigt |
| `1f02` | 0 | i16 × 0,1 °C | Warmwasser, Fühler vermutlich oben im Speicher | bei einer Ladung bestätigt |
| `1d02` | 0 | i16 × 0,1 °C | Rücklauf | **unsicher**, passt zu Anlegethermometer und Verlauf |
| `9a01` | 8 | u16 × 0,1 °C | aktueller Raum-Soll des direkten Heizkreises (DK) | bestätigt |
| `9a01` | 1 | u16 × 0,1 °C | Vorlauf-Soll DK aus der Heizkurve | bestätigt |
| `9a01` | 0 | u8 | Status DK, Werte 0, 1 und 3 beobachtet | offen |
| `9a01` | 3 | u8 | Heizkreis DK freigegeben: 1 bei Automatik, 0 bei Sommer. Die Bytes 10 und 11 wechseln mit. Andere Betriebsarten ungetestet | gut belegt |
| `2403` | 0–23 | Bytes | Schaltzeiten des aktuellen Tages, siehe unten | bestätigt |
| `bf01` | 2 | u16 × 0,1 °C | Soll an die Wärmepumpe: im Heizbetrieb der Vorlauf-Soll, bei Warmwasserladung WW-Soll + 10 K | gut belegt |
| `9d01` | 1 | u16 × 0,1 °C | aktiver Warmwasser-Soll, vermutlich laut Zeitprogramm | wahrscheinlich |
| `be01` | 6 | Bit 0x40 | Warmwasserladung aktiv | bei einer Ladung bestätigt |
| `1202` | 0 | u8 | Verdichter an | bestätigt |
| `2602` | 0 | `ff ff` = an | Ausgang Verdichter, folgt etwa 3 s auf `1202` | gut belegt |
| `2802` | 0 | `ff ff` = an | Ladepumpe oder Umschaltventil? | offen |
| `0a05` | 0 | u32, Sekunden | Betriebszeit Verdichter | mit Display bestätigt |
| `0b05` | 0 | u32 | Verdichterstarts | mit Display bestätigt |
| `1205` | 0 | u32, Sekunden | zweiter Laufzeitzähler, läuft parallel zu `0a05` | offen |
| `4600` | 0–6 | Bytes | Regleruhr: Sekunde (?), Minute, Stunde, Tag, Monat, Jahr, Wochentag (5 = Freitag) | eindeutig |

**Temperaturrahmen `1c02`, `1d02`, `1f02`:** Bei Offset 2 steht ein zweiter, fast gleicher Wert, bei Offset 4 derselbe Wert in 1/60 °C (u16). `1e02`, `2002` und `2202` bis `2502` sind gleich aufgebaut, liefern aber `c0 ff`, vermutlich nicht angeschlossene Fühler.

## Schaltzeiten

Eine Schaltzeit ist **ein Byte: Stunde << 3 | Zehnerminuten**. Beispiele: `30` = 06:00, `5d` = 11:50, `b0` = 22:00.

**`2403`: aktueller Tag im gewählten Programm**, kommt etwa alle 23 s. Je Kreis 3 Fenster zu 2 Byte (Beginn, Ende), `00 00` = unbenutzt.

| Offset | Kreis |
|---|---|
| 0–5 | direkter Heizkreis (DK) |
| 6–11 | vermutlich Mischerkreis 1 |
| 12–17 | vermutlich Mischerkreis 2 |
| 18–23 | Warmwasser |

Im Sommerbetrieb aktualisiert der Regler die DK-Zeiten nicht. Sie gelten nur, wenn `9a01`[3] = 1 ist. Eine Programmnummer (P1, P3 usw.) wurde nicht gefunden.

**Wochenprogramme**, je 74 Byte, erscheinen nur beim Öffnen des Zeitprogramm-Menüs am Regler: `ea03` = DK, `f303` = Warmwasser (beide mit Programm P3 beobachtet).

- 11 Byte Kopf, Bedeutung offen. Er enthält vermutlich Reste der letzten Bearbeitung.
- Danach 7 Tage zu je 9 Byte: 3 Fenster zu 3 Byte (Beginn, Ende, drittes Byte bisher immer `00`).
- Der zweite Block ist Montag (durch eine Änderung belegt), der erste demnach Sonntag.

## Bestätigungen und Menü

Typen mit gesetztem Bit 7 in `typ2` und Nutzdaten `59` gehören offenbar zum Typ ohne dieses Bit, z. B. `f383` zu `f303`.

- `d280`, `d380`, `d480`, `d580` = `59`: bei jedem Wechsel von Betriebsart oder Programm, ohne Angabe wohin
- `d200` (DK) bzw. `d500` (Warmwasser) mit `sub` = `00` und den Werten `fe`, `ff`: beim Verlassen des Zeitprogramm-Menüs

## Parameter-Nachrichten

Werden am Regler Einstellungen geändert, erscheinen Rahmen mit `sub` ≠ `00`. `sub` ist die Parameternummer, die Nutzdaten enthalten den neuen Wert.

| Typ | sub | Bedeutung | Kodierung |
|---|---|---|---|
| `d200`, `d300`, `d400` | `07` | Raum-Soll Tag | × 10 |
| `d200`, `d300`, `d400` | `09` | Raum-Soll Nacht | × 10 |
| `d200` | `13` | Heizkurve | × 100 |
| `d500` | `07` | Warmwasser-Soll | × 10, nur das Low-Byte |

`d200` bis `d400` sind vermutlich die Heizkreise, `d500` das Warmwasser. Bei den beobachteten Nachrichten mit `len = 1` wird offenbar nur das Low-Byte übertragen: 46,0 °C = 460 = `0x01cc` erscheint als `cc`. Der Decoder schreibt diese Nachrichten nur ins Log.

## Noch offen

- Nicht gefunden: Vorlauf-Isttemperatur, Sole-Temperaturen, Störungen
- `fe01`/`ff01`, Offsets 9 bis 17: Werte ähnlich der Außentemperatur, eventuell gemittelt
- `ff01`, Offset 7 (u16): eventuell Stellgröße in 0,1 %
- `2201`, `2a01`: vermutlich Änderungszähler
- `ae01`/`b101`, Offset 10 (u24): vermutlich Timer in Sekunden
- `2702`: Ausgang, war auch bei stehendem Verdichter an (`ff ff`)
- `2e03`, Offset 29: Countdown in Sekunden vor dem Verdichterstart
- Signal auf Port-Pin 2

## Beispieldaten

| Datei | Inhalt |
|---|---|
| `samples/zyklisch-15s.bin` | zyklische Rahmen |
| `samples/parameter-60s.bin` | enthält zusätzlich Parameter-Nachrichten, weil Sollwerte verstellt wurden |

Auswerten mit `python tools/hoval_dump.py --replay <Datei>`.
