import { expect, test } from "@playwright/test";

test("replay transport edits only replay state", async ({ page }) => {
  const actions: Record<string, unknown>[] = [];
  const replay = { frame_index: 2, frame_count: 10, paused: true, speed: 1, source_time_s: 0.8 };
  const status = {
    mode: "replay", running: true, frame_id: 2, monotonic_ms: 800,
    target: null, depth: null,
    controller: { state: "DISARMED", yaw_deg: null, pitch_deg: null, button_pressed: false, feedback_available: false },
    blockers: ["Replay cannot open hardware interfaces"],
    rates: { color_hz: 0, depth_hz: 0, processed_hz: 0 },
  };
  const json = (body: unknown) => ({ status: 200, contentType: "application/json", body: JSON.stringify(body) });

  await page.route("**/api/status", (route) => route.fulfill(json(status)));
  await page.route("**/api/config", (route) => route.fulfill(json({ threshold: 72, min_area_px: 350, max_area_px: 25000, prediction_ms: 120 })));
  await page.route("**/api/sessions", (route) => route.fulfill(json([])));
  await page.route("**/api/preview/**", (route) => route.fulfill({ status: 404 }));
  await page.route("**/api/replay/status", (route) => route.fulfill(json(replay)));
  await page.route("**/api/replay/control", async (route) => {
    const action = route.request().postDataJSON() as Record<string, unknown>;
    actions.push(action);
    if (action.action === "play") replay.paused = false;
    if (action.action === "pause") replay.paused = true;
    if (action.action === "seek") replay.frame_index = action.frame_index as number;
    if (action.action === "speed") replay.speed = action.speed as number;
    await route.fulfill(json(replay));
  });

  await page.goto("/");
  await expect(page.locator(".mode-badge")).toHaveText("replay");
  await page.getByRole("button", { name: "Sessions" }).click();
  await expect(page.getByText("Replay transport")).toBeVisible();
  await expect(page.getByRole("button", { name: "Start recording" })).toHaveCount(0);
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByText("Playing", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await expect(page.getByText("Paused", { exact: true })).toBeVisible();

  const scrub = page.getByRole("slider", { name: "Replay frame" });
  await scrub.focus();
  await scrub.press("End");
  await page.getByRole("button", { name: "Seek to frame" }).click();
  await expect(page.getByText("Frame 10 / 10")).toBeVisible();
  await page.getByLabel("Replay speed").selectOption("2");
  await page.getByRole("button", { name: "Apply speed" }).click();

  expect(actions).toEqual([
    { action: "play" },
    { action: "pause" },
    { action: "seek", frame_index: 9 },
    { action: "speed", speed: 2 },
  ]);
});
