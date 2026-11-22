import { expect, test } from "@playwright/test";

test("camera recording page clears its preview on transport loss", async ({ page }) => {
  let online = true;
  await page.route("**/api/status", (route) => online
    ? route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({ camera: { health: "OK" }, visual_state: "MODEL_MISSING", recording_id: null }),
      })
    : route.abort());
  await page.route("**/api/sessions", (route) => route.fulfill({
    status: 200, contentType: "application/json", body: "[]",
  }));
  await page.route("**/api/preview/color", (route) => route.fulfill({ status: 404 }));

  await page.goto("/recordings");
  await expect(page.getByRole("button", { name: "Record balloon motion" })).toBeEnabled();
  await expect(page.locator("#preview")).toBeVisible();
  online = false;
  await expect(page.getByText("Camera connection unavailable")).toBeVisible({ timeout: 5000 });
  await expect(page.locator("#preview")).toBeHidden();
});
