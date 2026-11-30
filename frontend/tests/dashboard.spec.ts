import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("dashboard shows recorded usage and preserves the chat", async ({
  page,
  request,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  const before = await request.get("/api/v1/metrics/overview?hours=24");
  expect(before.ok()).toBe(true);
  const base = await before.json();
  await page.goto("/");
  const message = "Existem duas A100 disponíveis?";
  await page.getByRole("textbox", { name: "Message" }).fill(message);
  await page.getByRole("textbox", { name: "Message" }).press("Enter");
  await expect(
    page.getByText("Sim. Há 2 NVIDIA A100", { exact: false }),
  ).toBeVisible({
    timeout: 130_000,
  });
  const updated = await request.get("/api/v1/metrics/overview?hours=24");
  const latest = await updated.json();
  expect(latest.runs).toBeGreaterThanOrEqual(base.runs + 1);
  expect(latest.tools).toContainEqual(
    expect.objectContaining({ name: "check_availability" }),
  );
  await page.getByRole("link", { name: "Dashboard" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  const usage = page.getByRole("region", { name: "Chat usage" });
  await expect(
    usage.getByText(String(latest.runs), { exact: true }).first(),
  ).toBeVisible();
  await expect(
    usage.getByText("check_availability", { exact: true }),
  ).toBeVisible();
  const inventory = page.getByRole("region", { name: "Simulated inventory" });
  await expect(
    inventory.getByRole("row", { name: /NVIDIA RTX 4090/ }),
  ).toBeVisible();
  await inventory.getByText("Devices", { exact: true }).click();
  await expect(
    inventory.getByText("RTX4090-01", { exact: true }),
  ).toBeVisible();
  const offline = await request.get("/api/v1/evaluations/latest");
  expect(offline.ok()).toBe(true);
  const report = await offline.json();
  const evaluation = page.getByRole("region", { name: "Offline evaluation" });
  if (report.status === "measured") {
    await expect(
      evaluation.getByRole("rowheader", { name: report.modes[0].mode }),
    ).toBeVisible();
  } else {
    await expect(
      evaluation.getByText("No benchmark results published."),
    ).toBeVisible();
  }
  const range = page.waitForResponse((response) =>
    response.url().includes("hours=168"),
  );
  await page.getByRole("combobox", { name: "Period" }).selectOption("168");
  expect((await range).ok()).toBe(true);
  const refresh = page.waitForResponse((response) =>
    response.url().includes("hours=168"),
  );
  await page.getByRole("button", { name: "Refresh" }).click();
  expect((await refresh).ok()).toBe(true);
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(375);
  const audit = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(audit.violations).toEqual([]);
  await page.getByRole("link", { name: "Assistant", exact: true }).click();
  await expect(page.getByText(message, { exact: true })).toBeVisible();
});
