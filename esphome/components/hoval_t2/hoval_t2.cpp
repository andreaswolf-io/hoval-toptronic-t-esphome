#include "hoval_t2.h"

#include "esphome/core/hal.h"
#include "esphome/core/log.h"

namespace esphome {
namespace hoval_t2 {

static const char *const TAG = "hoval_t2";
// Ein Zähler gilt als "steht", wenn er so lange nicht gestiegen ist (Rahmen kommen ca. alle 23 s)
static const uint32_t COUNTER_IDLE_MS = 60000;
#ifdef USE_TEXT_SENSOR
static const size_t SCHEDULE_LEN = 6;
#endif

uint16_t HovalT2::crc16_kermit(const uint8_t *data, size_t len) {
  uint16_t crc = 0;
  for (size_t i = 0; i < len; i++) {
    crc ^= data[i];
    for (int b = 0; b < 8; b++)
      crc = (crc & 1) ? (crc >> 1) ^ 0x8408 : (crc >> 1);
  }
  return crc;
}

void HovalT2::setup() { this->buf_.reserve(MAX_BUFFER); }

void HovalT2::dump_config() {
  ESP_LOGCONFIG(TAG, "Hoval TopTronic T (Debug-Port, nur lesend)");
  ESP_LOGCONFIG(TAG, "  Daten-Timeout: %u ms, max. Sendeintervall: %u ms", this->data_timeout_ms_,
                this->max_interval_ms_);
#ifdef USE_SENSOR
  ESP_LOGCONFIG(TAG, "  Wert-Sensoren: %u", (unsigned) this->field_sensors_.size());
#endif
#ifdef USE_BINARY_SENSOR
  ESP_LOGCONFIG(TAG, "  Binär-Sensoren: %u", (unsigned) (this->bit_sensors_.size() + this->counter_sensors_.size()));
#endif
#ifdef USE_TEXT_SENSOR
  ESP_LOGCONFIG(TAG, "  Schaltzeiten: %u", (unsigned) this->schedule_sensors_.size());
#endif
}

void HovalT2::loop() {
  uint8_t chunk[64];
  size_t avail;
  while ((avail = this->available()) > 0) {
    size_t n = avail < sizeof(chunk) ? avail : sizeof(chunk);
    if (!this->read_array(chunk, n))
      break;
    this->buf_.insert(this->buf_.end(), chunk, chunk + n);
  }
  if (this->buf_.size() > MAX_BUFFER) {
    size_t drop = this->buf_.size() - MAX_BUFFER;
    this->bytes_dropped_ += drop;
    this->buf_.erase(this->buf_.begin(), this->buf_.begin() + drop);
  }
  while (this->parse_one_()) {
  }

  uint32_t now = millis();
  if (now - this->last_check_ms_ >= 5000) {
    this->last_check_ms_ = now;
    this->check_timeouts_(now);
  }
}

// Gibt true zurück, solange im Puffer noch etwas zu tun ist.
bool HovalT2::parse_one_() {
  auto &b = this->buf_;
  size_t i = 0;
  while (i < b.size()) {
    if (b[i] == FRAME_START && (i + 2 >= b.size() || b[i + 2] == FRAME_MID))
      break;
    i++;
  }
  if (i > 0) {
    this->bytes_dropped_ += i;
    b.erase(b.begin(), b.begin() + i);
  }
  if (b.size() < HEADER_LEN)
    return false;
  size_t total = HEADER_LEN + b[6] + 2;
  if (b.size() < total)
    return false;

  uint16_t stored = b[total - 2] | (uint16_t(b[total - 1]) << 8);
  if (crc16_kermit(b.data(), total - 2) == stored) {
    this->handle_frame_(b.data(), total);
    b.erase(b.begin(), b.begin() + total);
  } else {
    // falscher Sync oder Übertragungsfehler: ein Byte verwerfen, neu suchen
    this->bytes_dropped_++;
    b.erase(b.begin());
  }
  return true;
}

bool HovalT2::read_field_(const uint8_t *p, size_t plen, uint8_t off, uint8_t fmt, double *out) {
  static const uint8_t SIZES[] = {1, 1, 2, 2, 4};
  if (fmt > FMT_U32LE || size_t(off) + SIZES[fmt] > plen)
    return false;
  switch (fmt) {
    case FMT_U8:
      *out = p[off];
      break;
    case FMT_I8:
      *out = int8_t(p[off]);
      break;
    case FMT_U16LE:
      *out = uint16_t(p[off] | (p[off + 1] << 8));
      break;
    case FMT_I16LE:
      *out = int16_t(p[off] | (p[off + 1] << 8));
      break;
    case FMT_U32LE:
      *out = uint32_t(p[off]) | (uint32_t(p[off + 1]) << 8) | (uint32_t(p[off + 2]) << 16) |
             (uint32_t(p[off + 3]) << 24);
      break;
  }
  return true;
}

#ifdef USE_TEXT_SENSOR
// 3 Fenster zu je 2 Byte (Beginn, Ende); Byte = Stunde << 3 | Zehnerminuten. 00 00 = Fenster unbenutzt.
std::string HovalT2::format_schedule_(const uint8_t *w) {
  std::string out;
  for (size_t i = 0; i < SCHEDULE_LEN; i += 2) {
    const uint8_t a = w[i], b = w[i + 1];
    if (a == 0 && b == 0)
      continue;
    char part[24];
    snprintf(part, sizeof(part), "%02u:%02u–%02u:%02u", a >> 3, (a & 7) * 10, b >> 3, (b & 7) * 10);
    if (!out.empty())
      out += ", ";
    out += part;
  }
  return out.empty() ? "keine" : out;
}
#endif

void HovalT2::handle_frame_(const uint8_t *f, size_t len) {
  uint32_t now = millis();
  this->frames_ok_++;
  this->last_frame_ms_ = now;

  const uint16_t type = (uint16_t(f[3]) << 8) | f[4];
  const uint8_t sub = f[5];
  const uint8_t *payload = f + HEADER_LEN;
  const size_t plen = f[6];

  if (sub != 0) {
    // Parameter-Nachricht (z. B. Sollwert am Regler geändert). Nur protokollieren.
    char hex[3 * 16 + 1] = {0};
    for (size_t i = 0; i < plen && i < 16; i++)
      snprintf(hex + 3 * i, 4, "%02X ", payload[i]);
    ESP_LOGI(TAG, "Parameter: src=%02X typ=%04X sub=%02X len=%u daten=%s", f[1], type, sub, (unsigned) plen, hex);
    return;
  }
  ESP_LOGV(TAG, "Rahmen typ=%04X len=%u", type, (unsigned) plen);

#ifdef USE_SENSOR
  for (auto &fs : this->field_sensors_) {
    if (fs.type != type)
      continue;
    double raw;
    if (!read_field_(payload, plen, fs.offset, fs.fmt, &raw))
      continue;
    float value = float(raw * fs.mult);
    fs.last_seen = now;
    if (!fs.published || value != fs.last || now - fs.last_publish >= this->max_interval_ms_) {
      fs.sensor->publish_state(value);
      fs.last = value;
      fs.last_publish = now;
      fs.published = true;
    }
  }
#endif
#ifdef USE_BINARY_SENSOR
  for (auto &bs : this->bit_sensors_) {
    if (bs.type != type || bs.offset >= plen)
      continue;
    int8_t state = (payload[bs.offset] & bs.mask) ? 1 : 0;
    if (state != bs.last) {
      bs.sensor->publish_state(state);
      bs.last = state;
    }
  }
  for (auto &cs : this->counter_sensors_) {
    double raw;
    if (cs.type != type || !read_field_(payload, plen, cs.offset, FMT_U32LE, &raw))
      continue;
    uint32_t v = uint32_t(raw);
    if (cs.has_prev && v > cs.prev)
      cs.last_rise = now;
    // erster Rahmen: Zustand noch offen, erst beim zweiten entscheiden
    if (cs.has_prev) {
      int8_t state = (cs.last_rise != 0 && now - cs.last_rise < COUNTER_IDLE_MS) ? 1 : 0;
      if (state != cs.last) {
        cs.sensor->publish_state(state);
        cs.last = state;
      }
    }
    cs.prev = v;
    cs.has_prev = true;
  }
  if (this->data_ok_sensor_ != nullptr && this->data_ok_last_ != 1) {
    this->data_ok_sensor_->publish_state(true);
    this->data_ok_last_ = 1;
  }
#endif
#ifdef USE_TEXT_SENSOR
  for (auto &ss : this->schedule_sensors_) {
    if (ss.type != type || size_t(ss.offset) + SCHEDULE_LEN > plen)
      continue;
    ss.last_seen = now;
    std::string text = format_schedule_(payload + ss.offset);
    if (text != ss.last) {
      ss.sensor->publish_state(text);
      ss.last = text;
    }
  }
#endif
}

void HovalT2::check_timeouts_(uint32_t now) {
#ifdef USE_SENSOR
  for (auto &fs : this->field_sensors_) {
    if (fs.published && !std::isnan(fs.last) && now - fs.last_seen > this->data_timeout_ms_) {
      fs.sensor->publish_state(NAN);
      fs.last = NAN;
    }
  }
  if (now - this->last_stats_ms_ >= 60000) {
    this->last_stats_ms_ = now;
    if (this->frames_sensor_ != nullptr)
      this->frames_sensor_->publish_state(this->frames_ok_);
    if (this->dropped_sensor_ != nullptr)
      this->dropped_sensor_->publish_state(this->bytes_dropped_);
    ESP_LOGD(TAG, "Statistik: %u Rahmen ok, %u Bytes verworfen", this->frames_ok_, this->bytes_dropped_);
  }
#endif
#ifdef USE_BINARY_SENSOR
  bool ok = this->last_frame_ms_ != 0 && now - this->last_frame_ms_ < 10000;
  if (this->data_ok_sensor_ != nullptr && this->data_ok_last_ != (ok ? 1 : 0)) {
    this->data_ok_sensor_->publish_state(ok);
    this->data_ok_last_ = ok ? 1 : 0;
  }
  for (auto &cs : this->counter_sensors_) {
    if (cs.last == 1 && now - cs.last_rise >= COUNTER_IDLE_MS) {
      cs.sensor->publish_state(false);
      cs.last = 0;
    }
  }
#endif
#ifdef USE_TEXT_SENSOR
  for (auto &ss : this->schedule_sensors_) {
    // Home Assistant zeigt den Text "unknown" als "Unbekannt" an
    if (!ss.last.empty() && ss.last != "unknown" && now - ss.last_seen > this->data_timeout_ms_) {
      ss.sensor->publish_state("unknown");
      ss.last = "unknown";
    }
  }
#endif
}

}  // namespace hoval_t2
}  // namespace esphome
