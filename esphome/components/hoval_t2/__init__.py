"""Hoval TopTronic T – Decoder für den Debug-Port (nur lesend).

Rahmen: 21 | src | 0a | typ1 typ2 | sub | len | payload[len] | CRC-16/KERMIT LE
Siehe docs/protokoll.md im Projekt.
"""

import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import uart
from esphome.const import CONF_ID

DEPENDENCIES = ["uart"]
MULTI_CONF = False

CONF_HOVAL_T2_ID = "hoval_t2_id"
CONF_DATA_TIMEOUT = "data_timeout"
CONF_MAX_INTERVAL = "max_publish_interval"

hoval_t2_ns = cg.esphome_ns.namespace("hoval_t2")
HovalT2 = hoval_t2_ns.class_("HovalT2", cg.Component, uart.UARTDevice)

CONFIG_SCHEMA = (
    cv.Schema(
        {
            cv.GenerateID(): cv.declare_id(HovalT2),
            # Werte ohne neuen Rahmen werden nach dieser Zeit als "unbekannt" (NaN) gemeldet
            cv.Optional(CONF_DATA_TIMEOUT, default="120s"): cv.positive_time_period_milliseconds,
            # unveränderte Werte trotzdem spätestens so oft senden
            cv.Optional(CONF_MAX_INTERVAL, default="300s"): cv.positive_time_period_milliseconds,
        }
    )
    .extend(cv.COMPONENT_SCHEMA)
    .extend(uart.UART_DEVICE_SCHEMA)
)

FINAL_VALIDATE_SCHEMA = uart.final_validate_device_schema(
    "hoval_t2", baud_rate=9600, data_bits=8, parity="NONE", stop_bits=1, require_rx=True
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await uart.register_uart_device(var, config)
    cg.add(var.set_data_timeout(config[CONF_DATA_TIMEOUT]))
    cg.add(var.set_max_publish_interval(config[CONF_MAX_INTERVAL]))
