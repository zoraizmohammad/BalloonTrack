import { expect, test } from "@playwright/test";

test.afterEach(async ({ request }) => {
  if (process.env.BALLOONTRACK_LIVE_SIMULATION === "1") {
    await request.post("http://127.0.0.1:8000/api/simulation/button", { data: { pressed: false } });
  }
});

test("simulated button accepts one action and requires release and rearm", async ({ page, request }) => {
  test.skip(process.env.BALLOONTRACK_LIVE_SIMULATION !== "1", "Requires a running simulation backend at port 8000");
  await request.post("http://127.0.0.1:8000/api/control/stop");
  await request.post("http://127.0.0.1:8000/api/simulation/button", { data: { pressed: false } });
  expect((await request.post("http://127.0.0.1:8000/api/simulation/track")).ok()).toBe(true);
  await page.goto("/");
  await expect(page.getByText("Backend connected")).toBeVisible();
  await expect(page.locator(".mode-badge")).toHaveText("simulation");
  const rearm = page.getByRole("button", { name: "Rearm simulated tracking" });
  const press = page.getByRole("button", { name: "Press simulated button" });
  let accepted = false;
  let acceptedCount = 0;
  for (let attempt = 0; attempt < 8 && !accepted; attempt += 1) {
    const current = await (await request.get("http://127.0.0.1:8000/api/status")).json() as { controller: { state: string } };
    if (current.controller.state === "DISARMED") await request.post("http://127.0.0.1:8000/api/simulation/track");
    await expect(press).toBeEnabled({ timeout: 10000 });
    const before = await (await request.get("http://127.0.0.1:8000/api/status")).json() as { controller: { simulated_action_count: number } };
    await press.click();
    await page.waitForTimeout(150);
    const after = await (await request.get("http://127.0.0.1:8000/api/status")).json() as { controller: { simulated_action_count: number } };
    accepted = after.controller.simulated_action_count === before.controller.simulated_action_count + 1;
    acceptedCount = after.controller.simulated_action_count;
    if (!accepted) await request.post("http://127.0.0.1:8000/api/simulation/button", { data: { pressed: false } });
  }
  expect(accepted).toBe(true);
  const held = await (await request.post("http://127.0.0.1:8000/api/simulation/button", { data: { pressed: true } })).json() as { accepted_simulated_action: boolean; simulated_action_count: number };
  expect(held.accepted_simulated_action).toBe(false);
  expect(held.simulated_action_count).toBe(acceptedCount);
  await page.getByRole("button", { name: "Release simulated button" }).click();
  await expect(rearm).toBeEnabled();
  await rearm.click();
  await expect(page.getByText("Simulated tracking rearmed.")).toBeVisible();
});
