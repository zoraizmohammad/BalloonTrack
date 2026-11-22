import { expect, test } from "@playwright/test";

test("camera visual lock clears after status transport loss", async ({ page }) => {
  let online = true;
  const status = {
    mode: "camera", running: true, frame_id: 8, monotonic_ms: 1000,
    target: { detected: true, x_px: 120, y_px: 80, predicted_x_px: 120, predicted_y_px: 80, uncertainty_px: 4, track_state: "TRACKING", track_id: 2 },
    detections: [{ box_xywh: [100, 60, 40, 40], score: 0.9, track_id: 2, selected: true }],
    tracks: [{ track_id: 2, state: "TRACKING", x_px: 120, y_px: 80 }],
    visual_state: "TRACKING", depth: { valid: false, range_m: null, source: "unavailable" },
    camera: { health: "OK", source: "test-camera", backend: "V4L2", width_px: 640, height_px: 480, requested_fps: 15, reported_fps: 15, dropped_reads: 0, overwritten_frames: 0 },
    detector: { health: "READY" }, controller: { state: "UNAVAILABLE", yaw_deg: null, pitch_deg: null, button_pressed: false, feedback_available: false },
    blockers: [], rates: { color_hz: 15, depth_hz: 0, processed_hz: 10 }, receipt_age_ms: 20, result_age_ms: 25, processing_latency_ms: 12,
  };
  await page.route("**/api/status", (route) => online ? route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify(status) }) : route.abort());
  await page.route("**/api/config", (route) => route.fulfill({ status: 200, contentType: "application/json", body: JSON.stringify({ schema_version: 1, threshold: 72, min_area_px: 350, max_area_px: 25000, prediction_ms: 120, score_threshold: 0.5, min_visual_size_px: 12, track_expiry_ms: 500, roi: null }) }));
  await page.route("**/api/preview/color", (route) => route.fulfill({ status: 404 }));
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Record camera clips" })).toBeVisible();
  await expect(page.getByText("#2 TRACKING")).toBeVisible();
  await expect(page.getByText("Unavailable").first()).toBeVisible();
  online = false;
  await expect(page.getByText("Backend disconnected")).toBeVisible({ timeout: 5000 });
  await expect(page.getByText("#2 TRACKING")).toHaveCount(0);
});
