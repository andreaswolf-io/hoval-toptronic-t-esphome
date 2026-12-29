#pragma once

#include <cmath>
#include <string>
#include <vector>

#include "esphome/core/component.h"
#include "esphome/components/uart/uart.h"
#ifdef USE_SENSOR
#include "esphome/components/sensor/sensor.h"
#endif
#ifdef USE_BINARY_SENSOR
#include "esphome/components/binary_sensor/binary_sensor.h"
#endif
#ifdef USE_TEXT_SENSOR
#include "esphome/components/text_sensor/text_sensor.h"
#endif

namespace esphome {
namespace hoval_t2 {

// Rahmen: 21 | src | 0a | typ1 typ2 | sub | len | payload[len] | CRC-16/KERMIT LE
static const uint8_t FRAME_START = 0x21;
static const uint8_t FRAME_MID = 0x0A;
static const size_t HEADER_LEN = 7;
static const size_t MAX_BUFFER = 1024;

enum FieldFormat : uint8_t { FMT_U8 = 0, FMT_I8, FMT_U16LE, FMT_I16LE, FMT_U32LE };

class HovalT2 : public Component, public uart::UARTDevice {
 public:
  void setup() override;
  void loop() override;
  void dump_config() override;
  float get_setup_priority() const override { return setup_priority::DATA; }

  void set_data_timeout(uint32_t ms) { this->data_timeout_ms_ = ms; }
  void set_max_publish_interval(uint32_t ms) { this->max_interval_ms_ = ms; }

#ifdef USE_SENSOR
  void add_field_sensor(sensor::Sensor *s, uint16_t type, uint8_t offset, uint8_t fmt, float mult) {
    this->field_sensors_.push_back({s, type, offset, fmt, mult});
  }
  void set_frames_sensor(sensor::Sensor *s) { this->frames_sensor_ = s; }
  void set_dropped_sensor(sensor::Sensor *s) { this->dropped_sensor_ = s; }
#endif
#ifdef USE_BINARY_SENSOR
  void add_bit_sensor(binary_sensor::BinarySensor *s, uint16_t type, uint8_t offset, uint8_t mask) {
    this->bit_sensors_.push_back({s, type, offset, mask});
  }
  void add_counter_sensor(binary_sensor::BinarySensor *s, uint16_t type, uint8_t offset) {
    this->counter_sensors_.push_back({s, type, offset});
  }
  void set_data_ok_sensor(binary_sensor::BinarySensor *s) { this->data_ok_sensor_ = s; }
#endif
#ifdef USE_TEXT_SENSOR
  void add_schedule_sensor(text_sensor::TextSensor *s, uint16_t type, uint8_t offset) {
    this->schedule_sensors_.push_back({s, type, offset});
  }
#endif

  static uint16_t crc16_kermit(const uint8_t *data, size_t len);

 protected:
  bool parse_one_();
  void handle_frame_(const uint8_t *frame, size_t len);
  void check_timeouts_(uint32_t now);
  static bool read_field_(const uint8_t *payload, size_t plen, uint8_t offset, uint8_t fmt, double *out);

  std::vector<uint8_t> buf_;
  uint32_t frames_ok_{0};
  uint32_t bytes_dropped_{0};
  uint32_t last_frame_ms_{0};
  uint32_t last_check_ms_{0};
  uint32_t last_stats_ms_{0};
  uint32_t data_timeout_ms_{120000};
  uint32_t max_interval_ms_{300000};

#ifdef USE_SENSOR
  struct FieldSensor {
    sensor::Sensor *sensor;
    uint16_t type;
    uint8_t offset;
    uint8_t fmt;
    float mult;
    float last{NAN};
    uint32_t last_seen{0};
    uint32_t last_publish{0};
    bool published{false};
  };
  std::vector<FieldSensor> field_sensors_;
  sensor::Sensor *frames_sensor_{nullptr};
  sensor::Sensor *dropped_sensor_{nullptr};
#endif
#ifdef USE_BINARY_SENSOR
  struct BitSensor {
    binary_sensor::BinarySensor *sensor;
    uint16_t type;
    uint8_t offset;
    uint8_t mask;
    int8_t last{-1};
  };
  struct CounterSensor {
    binary_sensor::BinarySensor *sensor;
    uint16_t type;
    uint8_t offset;
    uint32_t prev{0};
    bool has_prev{false};
    uint32_t last_rise{0};
    int8_t last{-1};
  };
  std::vector<BitSensor> bit_sensors_;
  std::vector<CounterSensor> counter_sensors_;
  binary_sensor::BinarySensor *data_ok_sensor_{nullptr};
  int8_t data_ok_last_{-1};
#endif
#ifdef USE_TEXT_SENSOR
  struct ScheduleSensor {
    text_sensor::TextSensor *sensor;
    uint16_t type;
    uint8_t offset;
    std::string last{};
    uint32_t last_seen{0};
  };
  static std::string format_schedule_(const uint8_t *windows);
  std::vector<ScheduleSensor> schedule_sensors_;
#endif
};

}  // namespace hoval_t2
}  // namespace esphome
