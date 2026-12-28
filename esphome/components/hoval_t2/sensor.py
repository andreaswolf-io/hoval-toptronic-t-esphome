import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import sensor
from esphome.const import (
    CONF_TYPE,
    ENTITY_CATEGORY_DIAGNOSTIC,
    STATE_CLASS_TOTAL_INCREASING,
)

from . import CONF_HOVAL_T2_ID, HovalT2

DEPENDENCIES = ["hoval_t2"]

CONF_MESSAGE_TYPE = "message_type"
CONF_OFFSET = "offset"
CONF_FORMAT = "format"
CONF_MULTIPLY = "multiply"

FORMATS = {"u8": 0, "i8": 1, "u16le": 2, "i16le": 3, "u32le": 4}

HUB = cv.Schema({cv.GenerateID(CONF_HOVAL_T2_ID): cv.use_id(HovalT2)})

CONFIG_SCHEMA = cv.typed_schema(
    {
        # Wert aus einem zyklischen Datenrahmen
        "field": sensor.sensor_schema()
        .extend(HUB)
        .extend(
            {
                cv.Required(CONF_MESSAGE_TYPE): cv.int_range(min=0, max=0xFFFF),
                cv.Required(CONF_OFFSET): cv.int_range(min=0, max=255),
                cv.Optional(CONF_FORMAT, default="i16le"): cv.one_of(*FORMATS, lower=True),
                cv.Optional(CONF_MULTIPLY, default=1.0): cv.float_,
            }
        ),
        # Diagnose: Anzahl gültiger Rahmen seit Start
        "frames": sensor.sensor_schema(
            accuracy_decimals=0,
            state_class=STATE_CLASS_TOTAL_INCREASING,
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
        ).extend(HUB),
        # Diagnose: verworfene Bytes (CRC-Fehler, Müll) seit Start
        "dropped_bytes": sensor.sensor_schema(
            accuracy_decimals=0,
            state_class=STATE_CLASS_TOTAL_INCREASING,
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
        ).extend(HUB),
    },
    default_type="field",
    lower=True,
)


async def to_code(config):
    hub = await cg.get_variable(config[CONF_HOVAL_T2_ID])
    sens = await sensor.new_sensor(config)
    kind = config[CONF_TYPE]
    if kind == "field":
        cg.add(
            hub.add_field_sensor(
                sens,
                config[CONF_MESSAGE_TYPE],
                config[CONF_OFFSET],
                FORMATS[config[CONF_FORMAT]],
                config[CONF_MULTIPLY],
            )
        )
    elif kind == "frames":
        cg.add(hub.set_frames_sensor(sens))
    else:
        cg.add(hub.set_dropped_sensor(sens))
