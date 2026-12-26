#include "esp_chip_info.h"
#include "esp_err.h"
#include "esp_log.h"
#include "esp_system.h"
#include "led_strip.h"
#include "led_strip_rmt.h"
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

    while (true) {
        ESP_LOGI(kTag, "READY: no transmission requested");
        vTaskDelay(pdMS_TO_TICKS(5000));
    }
}
