import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import text_sensor

from . import CONF_HOVAL_T2_ID, HovalT2

DEPENDENCIES = ["hoval_t2"]

CONF_MESSAGE_TYPE = "message_type"
CONF_OFFSET = "offset"

# Schaltzeiten eines Kreises als Text, z. B. "03:30–09:30, 12:30–18:00".
# Ab offset: 3 Fenster zu je 2 Byte (Beginn, Ende), je Byte Stunde << 3 | Zehnerminuten.
CONFIG_SCHEMA = text_sensor.text_sensor_schema(icon="mdi:clock-outline").extend(
    {
        cv.GenerateID(CONF_HOVAL_T2_ID): cv.use_id(HovalT2),
        cv.Required(CONF_MESSAGE_TYPE): cv.int_range(min=0, max=0xFFFF),
        cv.Required(CONF_OFFSET): cv.int_range(min=0, max=255),
    }
)


async def to_code(config):
    hub = await cg.get_variable(config[CONF_HOVAL_T2_ID])
    ts = await text_sensor.new_text_sensor(config)
    cg.add(hub.add_schedule_sensor(ts, config[CONF_MESSAGE_TYPE], config[CONF_OFFSET]))
