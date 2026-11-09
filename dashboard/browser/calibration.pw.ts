import { expect, test } from "@playwright/test";

test("calibration profile controls use versioned backend operations", async ({ page }) => {
  const calls: string[] = [];
  const profile = {
    schema_version: 1, profile_id: "synthetic-draft", color: { device_id: "synthetic-color", width_px: 640, height_px: 480,
      focal_x_px: 500, focal_y_px: 500, center_x_px: 320, center_y_px: 240, distortion: [0, 0, 0, 0] },
    depth: null, depth_quantity: null, depth_to_color: null, color_to_platform: null, evidence: null,
  };
  const previous = { ...profile, profile_id: "previous-draft" };
  let active = previous;
  let profiles = [{ profile_id: previous.profile_id, imported_at: "2026-11-08T00:00:00Z", active: true }];
  const json = (body: unknown) => ({ status: 200, contentType: "application/json", body: JSON.stringify(body) });
  await page.route("**/api/status", (route) => route.fulfill(json({ mode: "simulation", running: true, frame_id: 1, monotonic_ms: 1,
    target: null, depth: null, controller: { state: "DISARMED", yaw_deg: null, pitch_deg: null, button_pressed: false, feedback_available: false },
    blockers: [], rates: { color_hz: 0, depth_hz: 0, processed_hz: 0 } })));
  await page.route("**/api/config", (route) => route.fulfill(json({ schema_version: 1, threshold: 72, min_area_px: 350, max_area_px: 25000, prediction_ms: 120 })));
  await page.route("**/api/config/history", (route) => route.fulfill(json([])));
  await page.route("**/api/calibration/active", (route) => route.fulfill(json(active)));
  await page.route("**/api/calibration/profiles", async (route) => {
    if (route.request().method() === "POST") {
      const body = route.request().postDataJSON() as { profile_id: string };
      calls.push(`import:${body.profile_id}`);
      profiles = [{ profile_id: body.profile_id, imported_at: "2026-11-08T01:00:00Z", active: false }, ...profiles];
      await route.fulfill(json(profiles[0]));
    } else await route.fulfill(json(profiles));
  });
  await page.route("**/api/calibration/activate/*", async (route) => {
    calls.push("activate");
    active = profile;
    profiles = profiles.map((item) => ({ ...item, active: item.profile_id === profile.profile_id }));
    await route.fulfill(json(profile));
  });
  await page.route("**/api/calibration/rollback", async (route) => {
    calls.push("rollback");
    active = previous;
    profiles = profiles.map((item) => ({ ...item, active: item.profile_id === previous.profile_id }));
    await route.fulfill(json(previous));
  });

  await page.goto("/");
  await page.getByRole("button", { name: "Calibration & tuning" }).click();
  await expect(page.getByText(/Active: previous-draft/)).toBeVisible();
  await page.getByLabel("Import validated profile JSON").fill(JSON.stringify(profile));
  await page.getByRole("button", { name: "Import profile" }).click();
  await expect(page.getByText("Calibration profile imported as an immutable revision.")).toBeVisible();
  await page.locator(".calibration-list").getByText("synthetic-draft").locator("..").getByRole("button", { name: "Activate" }).click();
  await expect(page.getByText(/Active: synthetic-draft/)).toBeVisible();
  await page.getByRole("button", { name: "Roll back activation" }).click();
  await expect(page.getByText(/Active: previous-draft/)).toBeVisible();
  expect(calls).toEqual(["import:synthetic-draft", "activate", "rollback"]);
});
