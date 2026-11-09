#include "safety.h"

#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"

void app_main(void) {
    bt_safety safety;
    // Board input pins and all actuator interfaces are unreviewed; remain disarmed.
    bt_safety_init(&safety, false);
    for (;;) {
        uint64_t now_ms = (uint64_t)esp_timer_get_time() / 1000u;
        (void)bt_safety_tick(&safety, false, false, false, now_ms);
        vTaskDelay(pdMS_TO_TICKS(20));
    }
}
