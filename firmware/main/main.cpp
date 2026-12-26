#include "esp_chip_info.h"
#include "esp_err.h"
#include "esp_log.h"
#include "esp_system.h"
#include "esp_timer.h"
#include "flight_runtime.h"
#include "led_strip.h"
#include "led_strip_rmt.h"
#include <cstdio>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace {
constexpr char kTag[] = "FakeBees";
constexpr gpio_num_t kStatusLedGpio = GPIO_NUM_48;
constexpr uint8_t kStatusLedBrightness = 16;

led_strip_handle_t create_status_led() {
    led_strip_config_t strip_config{};
    strip_config.strip_gpio_num = kStatusLedGpio;
    strip_config.max_leds = 1;
    strip_config.led_model = LED_MODEL_WS2812;
    strip_config.color_component_format = LED_STRIP_COLOR_COMPONENT_FMT_GRB;

    led_strip_rmt_config_t rmt_config{};
    rmt_config.clk_src = RMT_CLK_SRC_DEFAULT;
    rmt_config.resolution_hz = 10 * 1000 * 1000;
    rmt_config.mem_block_symbols = 64;

    led_strip_handle_t strip = nullptr;
    const esp_err_t result =
        led_strip_new_rmt_device(&strip_config, &rmt_config, &strip);
    if (result != ESP_OK) {
        ESP_LOGW(kTag, "LED_INIT_FAILED: %s", esp_err_to_name(result));
        return nullptr;
    }
    return strip;
}

void set_status_led(led_strip_handle_t strip, uint8_t red, uint8_t green,
                    uint8_t blue) {
    if (strip == nullptr) {
        return;
    }
    const auto scale = [](uint8_t value) -> uint8_t {
        return static_cast<uint8_t>(
            (static_cast<uint16_t>(value) * kStatusLedBrightness) / 255);
    };
    if (led_strip_set_pixel(strip, 0, scale(red), scale(green), scale(blue)) !=
        ESP_OK) {
        ESP_LOGW(kTag, "LED_SET_FAILED");
        return;
    }
    const esp_err_t result = led_strip_refresh(strip);
    if (result != ESP_OK) {
        ESP_LOGW(kTag, "LED_REFRESH_FAILED: %s", esp_err_to_name(result));
    }
}

void run_led_self_test(led_strip_handle_t strip) {
    if (strip == nullptr) {
        ESP_LOGW(kTag, "LED_SELF_TEST_SKIPPED: LED initialization failed");
        return;
    }

    ESP_LOGI(kTag, "LED_SELF_TEST_START: GPIO48 WS2812");
    constexpr TickType_t color_duration = pdMS_TO_TICKS(250);
    set_status_led(strip, 255, 255, 255);
    vTaskDelay(color_duration);
    set_status_led(strip, 255, 0, 0);
    vTaskDelay(color_duration);
    set_status_led(strip, 0, 255, 0);
    vTaskDelay(color_duration);
    set_status_led(strip, 0, 0, 255);
    vTaskDelay(color_duration);
    set_status_led(strip, 255, 255, 255);
    vTaskDelay(color_duration);
    led_strip_clear(strip);
    ESP_LOGI(kTag, "LED_SELF_TEST_COMPLETE");
}

void log_flight_sample(const FlightSample& sample) {
    std::printf(
        "{\"event\":\"truth\",\"state\":\"%s\",\"flight_index\":%lu,"
        "\"elapsed_s\":%.3f,\"east_m\":%.3f,\"north_m\":%.3f,"
        "\"relative_altitude_m\":%.3f,\"speed_mps\":%.3f,"
        "\"heading_deg\":",
        flight_state_name(sample.state),
        static_cast<unsigned long>(sample.flight_index), sample.elapsed_s,
        sample.east_m, sample.north_m, sample.relative_altitude_m,
        sample.speed_mps);
    if (sample.has_heading) {
        std::printf("%.3f", sample.heading_deg);
    } else {
        std::printf("null");
    }
    std::printf(",\"phase_rad\":");
    if (sample.has_phase) {
        std::printf("%.6f", sample.phase_rad);
    } else {
        std::printf("null");
    }
    std::printf("}\n");
    std::fflush(stdout);
}

void run_fixed_flight_clock() {
    constexpr TickType_t tick_period = pdMS_TO_TICKS(100);
    constexpr double sample_period_s = 0.1;
    FlightState last_state = FlightState::kIdle;
    const int64_t start_us = esp_timer_get_time();
    const FlightTiming timing = fixed_flight_timing();

    ESP_LOGI(kTag, "FLIGHT_CLOCK_START: countdown_s=%.1f airborne_s=%.3f",
             timing.countdown_s, timing.airborne_s);
    while (true) {
        const double elapsed_s =
            static_cast<double>(esp_timer_get_time() - start_us) / 1000000.0;
        const FlightSample flight_sample =
            fixed_flight_sample(elapsed_s, sample_period_s);
        log_flight_sample(flight_sample);
        if (flight_sample.state != last_state) {
            last_state = flight_sample.state;
        }
        if (flight_sample.state == FlightState::kIdle) {
            break;
        }
        vTaskDelay(tick_period);
    }
    ESP_LOGI(kTag, "FLIGHT_CLOCK_COMPLETE: RF transmission remains disabled");
}
}

extern "C" void app_main() {
    esp_chip_info_t chip_info{};
    esp_chip_info(&chip_info);

    ESP_LOGI(kTag, "FakeBees firmware scaffold booted");
    ESP_LOGI(kTag, "Firmware stage: host model + hardware smoke test");
    ESP_LOGI(kTag, "RF transmission: disabled");
    ESP_LOGI(kTag, "Chip model: %d", chip_info.model);
    ESP_LOGI(kTag, "Chip revision: %d", chip_info.revision);
    ESP_LOGI(kTag, "Chip cores: %d", chip_info.cores);
    ESP_LOGI(kTag, "Free heap: %lu bytes",
             static_cast<unsigned long>(esp_get_free_heap_size()));

    led_strip_handle_t status_led = create_status_led();
    run_led_self_test(status_led);
    run_fixed_flight_clock();
}
