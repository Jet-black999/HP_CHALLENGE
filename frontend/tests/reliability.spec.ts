import { expect, test } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

// Explicit browser fixtures exercise client recovery; production never receives a mock mode.
const fixture = {
  answer: "Yes. 2 NVIDIA A100 are available in the simulated inventory.",
  session_id: "f0722efa-a1eb-4de5-82bb-144558185ff4",
  run_id: "281a5203-4d2e-4820-9b5f-9e995efda6d4",
  status: "answered",
  evidence: [
    {
      tool_name: "check_availability",
      arguments: { model: "A100", quantity: 2 },
      source: "simulated_inventory_sql",
      status: "success",
      data: {
        simulated: true,
        queried_at: "2026-11-25T20:00:00Z",
        available: 2,
        eligible_identifiers: ["A100-01", "A100-02"],
      },
    },
  ],
};
const chatUrl = "**/api/v1/chat";

for (const width of [320, 375, 768, 1440]) {
  test(`readable layout and WCAG audit at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: width < 500 ? 812 : 960 });
    const consoleErrors: string[] = [];
    page.on("pageerror", (error) => consoleErrors.push(error.message));
    await page.goto("/");
    await page.evaluate(() => document.fonts.ready);
    await expect(
      page.getByRole("heading", { name: "GPU inventory" }),
    ).toBeVisible();
    await expect(page.locator(".suggestions button")).toHaveCount(4);
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    expect(
      await page.evaluate(() => document.fonts.check('14px "JetBrains Mono"')),
    ).toBe(true);
    const audit = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(audit.violations).toEqual([]);
    await page.screenshot({
      path: `test-results/d03-home-${width}.png`,
      fullPage: true,
    });
    expect(consoleErrors).toEqual([]);
  });
}

test("429 waits for Retry-After and requires a manual retry", async ({
  page,
}) => {
  let calls = 0;
  await page.route(chatUrl, async (route) => {
    calls++;
    if (calls === 1)
      await route.fulfill({
        status: 429,
        headers: { "Retry-After": "1" },
        json: {
          error: {
            code: "inference_busy",
            message: "Busy",
            request_id: "fixture-request",
          },
        },
      });
    else await route.fulfill({ json: fixture });
  });
  await page.goto("/");
  await page.getByRole("textbox").fill("Are two A100 GPUs available?");
  await page.getByRole("textbox").press("Enter");
  await expect(page.getByRole("button", { name: /Retry in/ })).toBeDisabled();
  await expect(
    page.getByRole("button", { name: "Retry request" }),
  ).toBeEnabled();
  expect(calls).toBe(1);
  await page.getByRole("button", { name: "Retry request" }).click();
  await expect(page.getByText(fixture.answer, { exact: true })).toBeVisible();
  expect(calls).toBe(2);
  await expect(page.getByRole("textbox")).toBeFocused();
});

for (const [status, code, text] of [
  [503, "model_unavailable", "The local model is unavailable"],
  [504, "chat_timeout", "The local model exceeded its deadline"],
] as const) {
  test(`${status} has actionable recovery and inspectable request details`, async ({
    page,
  }) => {
    await page.route(chatUrl, (route) =>
      route.fulfill({
        status,
        json: {
          error: {
            code,
            message: "Unavailable",
            request_id: "fixture-request",
          },
          run_id: fixture.run_id,
        },
      }),
    );
    await page.goto("/");
    await page.getByRole("textbox").fill("A100?");
    await page.getByRole("textbox").press("Enter");
    await expect(page.getByRole("alert")).toContainText(text);
    await expect(
      page.getByRole("button", { name: "Retry request" }),
    ).toBeEnabled();
    await expect(page.getByText("Request: fixture-request")).not.toBeVisible();
    await page.getByText("Request details", { exact: true }).click();
    await expect(page.getByText("Request: fixture-request")).toBeVisible();
    const audit = await new AxeBuilder({ page })
      .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
      .analyze();
    expect(audit.violations).toEqual([]);
  });
}

test("disconnected API, expired session and explicit new conversation", async ({
  page,
}) => {
  await page.route(chatUrl, (route) => route.abort("connectionfailed"));
  await page.goto("/");
  await page.getByRole("textbox").fill("A100?");
  await page.getByRole("textbox").press("Enter");
  await expect(page.getByRole("alert")).toContainText("Cannot reach the API");
  await page.unroute(chatUrl);
  await page.route(chatUrl, (route) =>
    route.fulfill({
      status: 409,
      json: { error: { code: "session_expired", message: "Expired" } },
    }),
  );
  await page.getByRole("button", { name: "Retry request" }).click();
  await expect(page.getByRole("alert")).toContainText(
    "This conversation expired",
  );
  await expect(page.getByRole("textbox")).toBeDisabled();
  await page.getByRole("button", { name: "New conversation" }).first().click();
  await expect(page.getByRole("textbox")).toBeEnabled();
  await expect(
    page.getByRole("heading", { name: "GPU inventory" }),
  ).toBeVisible();
});

test("reload marks pending request interrupted without automatic resubmission", async ({
  page,
}) => {
  let calls = 0;
  await page.route(chatUrl, async (route) => {
    calls++;
    await new Promise((resolve) => setTimeout(resolve, 2000));
    await route.abort().catch(() => {});
  });
  await page.goto("/");
  await page.getByRole("textbox").fill("Are two A100 GPUs available?");
  await page.getByRole("textbox").press("Enter");
  await expect(page.getByRole("status")).toContainText("Running query");
  await page.reload();
  await expect(page.getByRole("alert")).toContainText("interrupted");
  expect(calls).toBe(1);
  await expect(
    page.getByRole("button", { name: "Retry request" }),
  ).toBeEnabled();
});

test("keyboard, evidence and bounded history survive reload with no HTML execution", async ({
  page,
}) => {
  await page.route(chatUrl, (route) =>
    route.fulfill({
      json: {
        ...fixture,
        answer: "<script>window.testInjected = true</script>",
      },
    }),
  );
  await page.goto("/");
  await page.keyboard.press("Tab");
  await expect(
    page.getByRole("link", { name: "Skip to message" }),
  ).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("textbox")).toBeFocused();
  await page.getByRole("textbox").fill("A100?");
  await page.getByRole("textbox").press("Shift+Enter");
  await expect(page.getByRole("textbox")).toHaveValue("A100?\n");
  await page.getByRole("textbox").press("Enter");
  await expect(
    page.getByText("<script>window.testInjected = true</script>", {
      exact: true,
    }),
  ).toBeVisible();
  expect(await page.evaluate(() => "testInjected" in window)).toBe(false);
  await page.getByText("SQL evidence").click();
  await expect(
    page.getByRole("link", { name: "Execution record" }),
  ).toBeVisible();
  const audit = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21aa"])
    .analyze();
  expect(audit.violations).toEqual([]);
  await page.reload();
  await expect(
    page.getByText("<script>window.testInjected = true</script>", {
      exact: true,
    }),
  ).toBeVisible();
});
