#!/usr/bin/env python3
"""Zeigt die Sensorwerte des ESPHome-Geräts hoval-wp über die native API (wie Home Assistant).

Aufruf: python tools/hoval_api_states.py [Sekunden] [Host]
Der API-Schlüssel wird aus esphome/secrets.yaml gelesen und nicht ausgegeben.
"""
import asyncio
import re
import sys
import time
from pathlib import Path

from aioesphomeapi import APIClient

SECRETS = Path(__file__).resolve().parent.parent / "esphome" / "secrets.yaml"


async def main(seconds: float, host: str) -> None:
    key = re.search(r'api_key:\s*"([^"]+)"', SECRETS.read_text()).group(1)
    client = APIClient(host, 6053, None, noise_psk=key)
    await client.connect(login=True)
    entities, _ = await client.list_entities_services()
    names = {e.key: (e.name, getattr(e, "unit_of_measurement", "") or "") for e in entities}
    states: dict[str, object] = {}
    t0 = time.monotonic()

    def on_state(s) -> None:
        name, unit = names.get(s.key, ("?", ""))
        value = getattr(s, "state", None)
        if isinstance(value, float):
            value = round(value, 2)
        if states.get(name, object()) != value:
            old = f"{states[name]} -> " if name in states else ""
            print(f"{time.monotonic() - t0:5.1f}s  {name}: {old}{value} {unit}".rstrip(), flush=True)
        states[name] = value

    client.subscribe_states(on_state)
    await asyncio.sleep(seconds)
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main(float(sys.argv[1]) if len(sys.argv) > 1 else 60, sys.argv[2] if len(sys.argv) > 2 else "hoval-wp.local"))
