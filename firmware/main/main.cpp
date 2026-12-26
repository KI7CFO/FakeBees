#include "esp_chip_info.h"
#include "esp_log.h"
#include "esp_system.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

namespace {
constexpr char kTag[] = "FakeBees";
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

    while (true) {
        ESP_LOGI(kTag, "READY: no transmission requested");
        vTaskDelay(pdMS_TO_TICKS(5000));
    }
}
