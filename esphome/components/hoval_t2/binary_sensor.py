import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import binary_sensor
from esphome.const import (
    CONF_TYPE,
    DEVICE_CLASS_CONNECTIVITY,
    DEVICE_CLASS_RUNNING,
    ENTITY_CATEGORY_DIAGNOSTIC,
)

from . import CONF_HOVAL_T2_ID, HovalT2

DEPENDENCIES = ["hoval_t2"]

CONF_MESSAGE_TYPE = "message_type"
CONF_OFFSET = "offset"
CONF_BITMASK = "bitmask"

HUB = cv.Schema({cv.GenerateID(CONF_HOVAL_T2_ID): cv.use_id(HovalT2)})
FIELD = {
    cv.Required(CONF_MESSAGE_TYPE): cv.int_range(min=0, max=0xFFFF),
    cv.Required(CONF_OFFSET): cv.int_range(min=0, max=255),
}

CONFIG_SCHEMA = cv.typed_schema(
    {
        # (payload[offset] & bitmask) != 0
        "field": binary_sensor.binary_sensor_schema()
        .extend(HUB)
        .extend(FIELD)
        .extend({cv.Optional(CONF_BITMASK, default=0xFF): cv.int_range(min=1, max=0xFF)}),
        # an, solange ein u32-Zähler (z. B. Laufzeit in s) steigt
        "counter_rising": binary_sensor.binary_sensor_schema(
            device_class=DEVICE_CLASS_RUNNING
        )
        .extend(HUB)
        .extend(FIELD),
        # an, solange gültige Rahmen ankommen
        "data_ok": binary_sensor.binary_sensor_schema(
            device_class=DEVICE_CLASS_CONNECTIVITY,
            entity_category=ENTITY_CATEGORY_DIAGNOSTIC,
        ).extend(HUB),
    },
    default_type="field",
    lower=True,
)


async def to_code(config):
    hub = await cg.get_variable(config[CONF_HOVAL_T2_ID])
    bs = await binary_sensor.new_binary_sensor(config)
    kind = config[CONF_TYPE]
    if kind == "field":
        cg.add(hub.add_bit_sensor(bs, config[CONF_MESSAGE_TYPE], config[CONF_OFFSET], config[CONF_BITMASK]))
    elif kind == "counter_rising":
        cg.add(hub.add_counter_sensor(bs, config[CONF_MESSAGE_TYPE], config[CONF_OFFSET]))
    else:
        cg.add(hub.set_data_ok_sensor(bs))
