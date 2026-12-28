#!/usr/bin/env python3
"""Mitschnitt am Debug-Port des Hoval-Reglers (TopTronic T), nur lesend.

Das JSONL-Format ({"time", "data"}) ist kompatibel zu phiresky/ebv-theta-to-mqtt,
dem Projekt, das den Debug-Port beim EBV Theta zuerst beschrieben hat.

  * Port wird automatisch gefunden (/dev/cu.usbserial-*, /dev/ttyUSB*)
  * schreibt NIE auf den Port
  * zusätzlich .bin mit den Rohbytes (für Hex-Editor, reveng usw.)
  * Live-Erkennung der Rahmen (21 src 0a ..., Längenfeld, CRC-16/KERMIT)
  * Statistik alle N Sekunden und Warnung, wenn gar nichts ankommt
  * --replay: wertet eine .bin-Datei aus, ohne Hardware
  * --scan: probiert mehrere Baudraten durch und bewertet, welche plausibel ist

Beispiele:
  python tools/hoval_dump.py                 # 9600 8N1 (am Hoval-Regler gemessen), automatischer Port
  python tools/hoval_dump.py --scan          # Baudrate suchen
  python tools/hoval_dump.py --replay samples/zyklisch-15s.bin
  python tools/hoval_dump.py --baud 19200 --parity E
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

SCAN_BAUDS = [1200, 2400, 4800, 9600, 19200, 38400, 57600, 115200]


# ---------------------------------------------------------------- CRC / Rahmen

def crc16_kermit(data: bytes) -> int:
    """CRC-16/KERMIT (Poly 0x1021 reflektiert = 0x8408, Init 0, kein XorOut)."""
    crc = 0
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0x8408 if crc & 1 else crc >> 1
    return crc


# Hoval-Rahmen (9600 8N1):
#   21 | src | 0a | typ1 typ2 | sub | len | payload[len] | crc16_kermit LE
# src: 0x0b (häufig) bzw. 0x0a (wie beim EBV Theta). CRC über alles ab 0x21.
# sub: bei den zyklischen Datenrahmen 00; bei Parameter-Nachrichten (Typ d2..d5 00)
#      die Parameternummer, z. B. 07 = Raum-Soll Tag.
START, MID = 0x21, 0x0A
HEADER = 7  # 21 src 0a t1 t2 sub len


def frame_info(frame: bytes) -> str:
    sub = f" sub={frame[5]:02x}" if frame[5] else ""
    return f"src={frame[1]:02x} typ={frame[3]:02x}{frame[4]:02x}{sub} len={frame[6]}"


def check_frame(frame: bytes) -> tuple[bool, str]:
    """Prüft Präfix, Länge und CRC eines vollständigen Rahmens."""
    if len(frame) < HEADER + 2 or frame[0] != START or frame[2] != MID:
        return False, f"kein Rahmen ({len(frame)} B)"
    info = frame_info(frame)
    if len(frame) != HEADER + frame[6] + 2:
        return False, f"{info} Länge {len(frame)} passt nicht"
    calc, stored = crc16_kermit(frame[:-2]), int.from_bytes(frame[-2:], "little")
    if calc != stored:
        return False, f"{info} CRC falsch (calc={calc:04x} stored={stored:04x})"
    return True, info


class FrameSplitter:
    """Synchronisiert auf '21 ?? 0a', schneidet per Längenfeld, prüft CRC.

    Gültige Rahmen kommen als (True, frame), verworfene Bytes als (False, junk).
    """

    def __init__(self) -> None:
        self.buf = b""

    def _find_start(self, pos: int) -> int:
        while True:
            i = self.buf.find(bytes([START]), pos)
            if i < 0 or i + 3 > len(self.buf):
                return i  # -1 oder (noch) unvollständiger Header
            if self.buf[i + 2] == MID:
                return i
            pos = i + 1

    def feed(self, data: bytes) -> list[tuple[bool, bytes]]:
        self.buf += data
        out: list[tuple[bool, bytes]] = []
        while True:
            i = self._find_start(0)
            if i < 0:
                if self.buf:
                    out.append((False, self.buf))
                self.buf = b""
                break
            if i > 0:
                out.append((False, self.buf[:i]))
                self.buf = self.buf[i:]
            if len(self.buf) < HEADER:
                break
            total = HEADER + self.buf[6] + 2
            if len(self.buf) < total:
                break
            frame = self.buf[:total]
            if check_frame(frame)[0]:
                out.append((True, frame))
                self.buf = self.buf[total:]
            else:  # falscher Sync: ein Byte verwerfen und weitersuchen
                out.append((False, self.buf[:1]))
                self.buf = self.buf[1:]
        return out


# ---------------------------------------------------------------- Serial

def find_port() -> str:
    ports = sorted(glob.glob("/dev/cu.usbserial-*") + glob.glob("/dev/ttyUSB*"))
    if not ports:
        sys.exit("Kein USB-Seriell-Adapter gefunden (/dev/cu.usbserial-*). Steckt der FT232?")
    if len(ports) > 1:
        print(f"Mehrere Ports gefunden, nehme {ports[0]}: {ports}", file=sys.stderr)
    return ports[0]


def open_port(port: str, baud: int, parity: str, stopbits: int):
    import serial  # erst hier, damit CRC-Selbsttest ohne pyserial läuft

    if "://" in port:  # z. B. socket://hoval-wp.local:6638 (ESPHome stream_server)
        return serial.serial_for_url(port, baudrate=baud, timeout=0.2)

    s = serial.Serial()
    s.port = port
    s.baudrate = baud
    s.bytesize = serial.EIGHTBITS
    s.parity = {"N": serial.PARITY_NONE, "E": serial.PARITY_EVEN, "O": serial.PARITY_ODD}[parity]
    s.stopbits = serial.STOPBITS_TWO if stopbits == 2 else serial.STOPBITS_ONE
    s.timeout = 0.2
    # DTR/RTS nicht anfassen - ist nicht angeschlossen, aber sicher ist sicher
    s.dtr = False
    s.rts = False
    s.open()
    s.reset_input_buffer()
    return s


# ---------------------------------------------------------------- Modi

class Recorder:
    """Legt jeden empfangenen Block als JSONL-Zeile (mit Zeitstempel) und als Rohbytes ab."""

    def __init__(self, base: Path) -> None:
        base.parent.mkdir(parents=True, exist_ok=True)
        self.paths = [base.with_name(base.name + ext) for ext in (".jsonl", ".bin")]
        self._text = self.paths[0].open("w", encoding="utf8", buffering=1)
        self._raw = self.paths[1].open("wb", buffering=0)

    def write(self, block: bytes) -> None:
        stamp = datetime.now().astimezone().isoformat(timespec="milliseconds")
        self._text.write(json.dumps(dict(time=stamp, data=block.hex())) + "\n")
        self._raw.write(block)

    def close(self) -> None:
        self._text.close()
        self._raw.close()


class Monitor:
    """Zählt Rahmen und gibt sie auf Wunsch aus."""

    def __init__(self, quiet: bool = False) -> None:
        self.splitter = FrameSplitter()
        self.quiet = quiet
        self.received = self.frames = self.dropped = 0
        self.types: Counter[str] = Counter()

    def feed(self, block: bytes) -> None:
        self.received += len(block)
        for good, part in self.splitter.feed(block):
            if good:
                self.frames += 1
                self.types[part[3:5].hex()] += 1
                line = f"OK  {frame_info(part):<26} {part[HEADER:-2].hex(' ')}"
            else:
                self.dropped += len(part)
                line = f"??? {len(part)} B ohne Rahmen: {part.hex(' ')}"
            if not self.quiet:
                print(line)

    def summary(self) -> str:
        return (f"{self.received} Bytes, {self.frames} gültige Rahmen, "
                f"{self.dropped} verworfene Bytes, {len(self.types)} Typen")


def run_dump(args) -> None:
    port = args.port or find_port()
    mode = f"{args.baud}{args.parity}{args.stopbits}"
    recorder = Recorder(Path(args.out) / f"dump-{datetime.now():%Y%m%d-%H%M%S}-{mode}")
    monitor = Monitor(args.quiet)
    print(f"Port {port}, {args.baud} Baud, 8{args.parity}{args.stopbits} - nur lesend")
    print("Log: " + "\n     ".join(map(str, recorder.paths)) + "\nBeenden mit Ctrl-C\n")

    begin = time.monotonic()
    end = begin + args.duration if args.duration else float("inf")
    next_stats, silent_since = begin + args.stats, begin
    try:
        with open_port(port, args.baud, args.parity, args.stopbits) as conn:
            while (now := time.monotonic()) < end:
                if block := conn.read(max(1, conn.in_waiting)):
                    silent_since = now
                    recorder.write(block)
                    if args.raw:
                        print(block.hex(" "))
                    monitor.feed(block)
                elif now - silent_since > 10:
                    silent_since = now
                    print("... seit 10 s keine Daten - GND an Pin 4, RX an Pin 3? Baudrate?")
                if now >= next_stats:
                    next_stats = now + args.stats
                    print(f"[{datetime.now():%H:%M:%S}] {monitor.summary()}")
    except KeyboardInterrupt:
        pass
    finally:
        recorder.close()
        print(f"\nEnde. {monitor.summary()}")


def run_replay(args) -> None:
    monitor = Monitor(args.quiet)
    monitor.feed(Path(args.replay).read_bytes())
    print(f"\n{args.replay}: {monitor.summary()}, {len(monitor.splitter.buf)} Bytes Rest am Ende")


def run_scan(args) -> None:
    """Hört auf jeder Baudrate kurz zu und bewertet das Ergebnis."""
    port = args.port or find_port()
    print(f"Scan auf {port}, je {args.scan_seconds} s pro Einstellung, nur lesend\n")
    print(f"{'Einstellung':<12} {'Bytes':>6} {'Rahmen ok':>9} {'Müll-Bytes':>10} {'versch. Bytes':>13}  Hinweis")
    results = []
    for parity in args.scan_parity:
        for baud in SCAN_BAUDS:
            with open_port(port, baud, parity, args.stopbits) as s:
                buf = b""
                t_end = time.monotonic() + args.scan_seconds
                while time.monotonic() < t_end:
                    buf += s.read(256)
            splitter = FrameSplitter()
            parts = splitter.feed(buf) + [(False, splitter.buf)]
            ok = sum(1 for good, _ in parts if good)
            bad = sum(len(c) for good, c in parts if not good)
            distinct = len(set(buf))
            hint = ""
            if ok:
                hint = "<-- gültige Rahmen!"
            elif buf and buf.count(0) / len(buf) > 0.5:
                hint = "viele 0x00 -> eher zu hohe Baudrate / Rauschen"
            print(f"{baud:>7} 8{parity}{args.stopbits} {len(buf):>6} {ok:>9} {bad:>10} {distinct:>13}  {hint}")
            results.append((ok, len(buf), baud, parity, buf))
    best = max(results, key=lambda r: (r[0], r[1]))
    if best[0]:
        print(f"\nBeste Einstellung: {best[2]} 8{best[3]}{args.stopbits}")
    else:
        print("\nKeine gültigen Rahmen erkannt. Verkabelung prüfen, sonst anderes Protokoll -")
        print("dann mit --raw bei der Baudrate mitschneiden, die die meisten Bytes ohne 0x00-Flut liefert.")


def self_test() -> None:
    assert crc16_kermit(b"123456789") == 0x2189
    sp = FrameSplitter()
    f1 = bytes.fromhex("210b0a2d020003000000db6f")  # echte Rahmen vom Hoval-Regler
    f2 = bytes.fromhex("210a0a4600000700371112 0c1a057155".replace(" ", ""))
    assert check_frame(f1)[0] and check_frame(f2)[0]
    assert sp.feed(b"\x00\xff" + f1[:5]) == [(False, b"\x00\xff")]
    assert sp.feed(f1[5:] + f2 + b"\x21") == [(True, f1), (True, f2)]
    assert sp.buf == b"\x21"
    f3 = bytes.fromhex("210b0ad2000701f02ee3")  # Parameter-Nachricht (sub=07)
    assert FrameSplitter().feed(f3) == [(True, f3)]
    print("Selbsttest ok")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", help="z. B. /dev/cu.usbserial-XXXX (Standard: automatisch)")
    p.add_argument("--baud", type=int, default=9600)
    p.add_argument("--parity", choices="NEO", default="N")
    p.add_argument("--stopbits", type=int, choices=[1, 2], default=1)
    p.add_argument("--out", default="dumps", help="Zielordner für Logs (Standard: dumps)")
    p.add_argument("--stats", type=float, default=10, help="Statistik alle N Sekunden")
    p.add_argument("--duration", type=float, default=0, help="nach N Sekunden beenden (0 = endlos)")
    p.add_argument("--raw", action="store_true", help="jeden empfangenen Block als Hex ausgeben")
    p.add_argument("--quiet", action="store_true", help="keine Einzelrahmen ausgeben")
    p.add_argument("--replay", metavar="DATEI", help=".bin-Mitschnitt auswerten, ohne Port")
    p.add_argument("--scan", action="store_true", help="Baudraten durchprobieren")
    p.add_argument("--scan-seconds", type=float, default=5)
    p.add_argument("--scan-parity", default="N", help="Paritäten für den Scan, z. B. NE")
    p.add_argument("--selftest", action="store_true", help="CRC/Splitter testen, ohne Port")
    args = p.parse_args()

    if args.selftest:
        self_test()
    elif args.replay:
        run_replay(args)
    elif args.scan:
        run_scan(args)
    else:
        run_dump(args)


if __name__ == "__main__":
    main()
