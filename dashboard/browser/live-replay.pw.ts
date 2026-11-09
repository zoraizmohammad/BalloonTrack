import { expect, test } from "@playwright/test";

test("live replay backend advances and seeks without a hardware control", async ({ page }) => {
  test.skip(process.env.BALLOONTRACK_LIVE_REPLAY !== "1", "Requires a running replay backend at port 8000");
  await page.goto("/");
  await expect(page.locator(".mode-badge")).toHaveText("replay");
  await page.getByRole("button", { name: "Sessions" }).click();
  await expect(page.getByText("Replay transport")).toBeVisible();
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByText("Playing", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Pause", exact: true }).click();
  await expect(page.getByText("Paused", { exact: true })).toBeVisible();
  const slider = page.getByRole("slider", { name: "Replay frame" });
  await slider.focus();
  await slider.press("End");
  await page.getByRole("button", { name: "Seek to frame" }).click();
  await expect(page.locator(".replay-topline")).toContainText("Frame");
  await expect(page.getByRole("button", { name: "Start recording" })).toHaveCount(0);
});
