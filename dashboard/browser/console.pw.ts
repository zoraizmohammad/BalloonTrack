import { expect, test } from "@playwright/test";
import { mkdir } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const screenshotDir = fileURLToPath(new URL("../screenshots/", import.meta.url));

test("live simulator controls are connected to the backend", async ({ page, request }) => {
  const initialResponse = await request.get("http://127.0.0.1:8000/api/config");
  expect(initialResponse.ok()).toBeTruthy();
  const initialConfig = await initialResponse.json() as { threshold: number; min_area_px: number; max_area_px: number; prediction_ms: number };
  const priorSessions = await (await request.get("http://127.0.0.1:8000/api/sessions")).json() as { id: string }[];

  try {
    await page.goto("/");
    await expect(page.getByText("Backend connected")).toBeVisible();
    await expect(page.locator(".mode-badge")).toHaveText("simulation");
    await expect(page.getByText("Live tracking")).toBeVisible();
    await expect(page.locator('img[alt="Color camera live preview"]')).toBeVisible();
    await expect(page.locator('img[alt="Depth sensor live preview"]')).toBeVisible();
    await expect.poll(() => page.locator('img[alt="Color camera live preview"]').evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
    await mkdir(screenshotDir, { recursive: true });
    await page.screenshot({ path: `${screenshotDir}/live-simulator.png`, fullPage: true });

    await page.getByRole("button", { name: "Calibration & tuning" }).click();
    await expect(page.getByText("Calibration profiles")).toBeVisible();
    await page.getByLabel("Import validated profile JSON").fill("{");
    await page.getByRole("button", { name: "Import profile" }).click();
    await expect(page.getByText("Paste a valid JSON calibration profile.")).toBeVisible();
    const threshold = page.getByLabel(/Darkness threshold/);
    await threshold.fill("999");
    await expect(page.getByRole("button", { name: "Apply settings" })).toBeDisabled();
    await threshold.fill(String(initialConfig.threshold + 1));
    await page.getByRole("button", { name: "Apply settings" }).click();
    await expect(page.getByText("Detector settings applied.")).toBeVisible();
    const changedConfig = await (await request.get("http://127.0.0.1:8000/api/config")).json() as { threshold: number };
    expect(changedConfig.threshold).toBe(initialConfig.threshold + 1);
    await page.getByRole("button", { name: "Roll back one revision" }).click();
    await expect(page.getByText("Previous detector revision restored.")).toBeVisible();
    const restoredConfig = await (await request.get("http://127.0.0.1:8000/api/config")).json() as { threshold: number };
    expect(restoredConfig.threshold).toBe(initialConfig.threshold);

    await page.getByRole("button", { name: "Sessions" }).click();
    await page.getByRole("button", { name: "Start recording" }).click();
    await expect(page.getByRole("button", { name: "Stop recording" })).toBeVisible();
    await page.waitForTimeout(350);
    await page.getByRole("button", { name: "Stop recording" }).click();
    await expect(page.getByText("Recording stopped.")).toBeVisible();
    await expect(page.getByRole("cell", { name: "Complete" }).first()).toBeVisible();

    const currentSessions = await (await request.get("http://127.0.0.1:8000/api/sessions")).json() as { id: string }[];
    const recorded = currentSessions.find((session) => !priorSessions.some((prior) => prior.id === session.id));
    expect(recorded).toBeDefined();
    await page.getByRole("row").filter({ hasText: recorded!.id }).getByRole("button", { name: "Inspect" }).click();
    await expect(page.getByRole("heading", { name: "Source timeline" })).toBeVisible();
    await expect(page.locator(".timeline-summary")).toContainText("recorded frames");
    await page.getByRole("button", { name: "Dataset & evaluation" }).click();
    await page.getByLabel("Recording session").selectOption(recorded!.id);
    try {
      await expect(page.locator(".frame-item").first()).toBeVisible({ timeout: 15000 });
    } catch (error) {
      console.log(`Dataset session selected: ${await page.getByLabel("Recording session").inputValue()}`);
      console.log(await page.locator("body").innerText());
      await page.screenshot({ path: `${screenshotDir}/dataset-failure.png`, fullPage: true });
      throw error;
    }
    await expect.poll(() => page.locator(".review-image img").evaluate((image: HTMLImageElement) => image.naturalWidth)).toBeGreaterThan(0);
    await page.screenshot({ path: `${screenshotDir}/dataset-review.png`, fullPage: true });
    await expect(page.getByText("Ground-truth labels are entered by a reviewer")).toBeVisible();
    await expect(page.getByRole("button", { name: "Save manual label" })).toBeDisabled();
    await page.getByRole("button", { name: "Compare baselines" }).click();
    await expect(page.getByText(/latest median error/)).toBeVisible();

    await page.getByRole("button", { name: "Live" }).click();
    await page.getByRole("button", { name: "Stop and disarm" }).click();
    await expect(page.getByText("Controller stopped and disarmed.")).toBeVisible();
    const stopped = await (await request.get("http://127.0.0.1:8000/api/status")).json() as { controller: { state: string } };
    expect(stopped.controller.state).toBe("DISARMED");
  } finally {
    const restored = await request.put("http://127.0.0.1:8000/api/config", { data: initialConfig });
    expect(restored.ok()).toBeTruthy();
  }
});
