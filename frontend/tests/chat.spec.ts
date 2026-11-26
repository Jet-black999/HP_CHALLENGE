import { test, expect } from "@playwright/test";

test("real SQL-backed browser conversation, tab reload and device evidence", async ({
  page,
  request,
}) => {
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "GPU inventory" }),
  ).toBeVisible();
  const cards = await page.locator(".suggestions").boundingBox();
  const composer = await page.locator(".composer").boundingBox();
  expect(composer!.y).toBeGreaterThanOrEqual(cards!.y + cards!.height);
  await page.screenshot({
    path: "test-results/d03-desktop.png",
    fullPage: true,
  });
  await page
    .getByRole("textbox", { name: "Message" })
    .fill("Existem duas A100 disponíveis?");
  const firstPromise = page.waitForResponse(
    (r) => r.url().endsWith("/api/v1/chat") && r.request().method() === "POST",
    { timeout: 140_000 },
  );
  await page.getByRole("button", { name: "Send message" }).click();
  await expect(page.getByRole("status")).toContainText("Running query");
  const first = await firstPromise;
  expect(first.status()).toBe(200);
  const body = await first.json();
  expect(body.status).toBe("answered");
  expect(body.evidence[0].data.available).toBe(2);
  expect(body.evidence[0].data.can_allocate).toBe(true);
  await expect(page.getByText(body.answer, { exact: true })).toBeVisible();
  await page.getByText("SQL evidence", { exact: false }).click();
  await expect(
    page.getByText("A100-01 · A100-02", { exact: true }),
  ).toBeVisible();
  const trace = await request.get(`/api/v1/telemetry/runs/${body.run_id}`);
  expect(trace.ok()).toBeTruthy();
  const run = await trace.json();
  expect(run.origin).toBe("interactive");
  expect(run.tool_calls[0].name).toBe("check_availability");
  expect(run.input_tokens).toBeGreaterThan(0);
  expect(run.output_tokens).toBeGreaterThan(0);
  await test.info().attach("first-response-and-trace", {
    body: JSON.stringify({ response: body, trace: run }, null, 2),
    contentType: "application/json",
  });
  await page.reload();
  await expect(page.getByText(body.answer, { exact: true })).toBeVisible();
  const nextPromise = page.waitForResponse(
    (r) => r.url().endsWith("/api/v1/chat") && r.request().method() === "POST",
    { timeout: 140_000 },
  );
  await page.getByRole("textbox").fill("E três?");
  await page.getByRole("textbox").press("Enter");
  const next = await nextPromise;
  const followup = await next.json();
  expect(followup.session_id).toBe(body.session_id);
  expect(followup.evidence[0].data.can_allocate).toBe(false);
  expect(followup.evidence[0].data.quantity).toBe(3);
  await expect(page.getByText(followup.answer, { exact: true })).toBeVisible();
  const answerBounds = await page.locator(".answer").last().boundingBox();
  const inputBounds = await page.locator(".composer").boundingBox();
  expect(inputBounds!.y).toBeGreaterThanOrEqual(
    answerBounds!.y + answerBounds!.height,
  );
  await page.screenshot({
    path: "test-results/d03-conversation.png",
    fullPage: true,
  });
});

test("mobile layout, keyboard and new conversation", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/");
  await expect(
    page.getByRole("button", { name: "Send message" }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: "test-results/d03-mobile.png",
    fullPage: true,
  });
  await page.getByRole("textbox").fill("Reserve duas A100");
  await page.getByRole("textbox").press("Shift+Enter");
  expect(await page.getByRole("textbox").inputValue()).toContain("\n");
  await page.getByRole("textbox").press("Enter");
  await expect(
    page.getByText("No inventory query was executed."),
  ).toBeVisible();
  await page.getByRole("button", { name: "New conversation" }).click();
  await expect(
    page.getByRole("heading", { name: "GPU inventory" }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});

test("all four suggested questions return matching fresh SQL evidence", async ({
  page,
}) => {
  const cases = [
    {
      label: "Explore inventory",
      tool: "list_gpu_models",
      field: "models",
      expected: 5,
    },
    {
      label: "Check availability",
      tool: "check_availability",
      field: "available",
      expected: 2,
    },
    {
      label: "Filter by memory",
      tool: "search_gpu_devices",
      field: "count",
      expected: 16,
    },
    {
      label: "Available devices",
      tool: "search_gpu_devices",
      field: "count",
      expected: 10,
    },
  ];
  for (const item of cases) {
    await page.goto("/");
    const reset = page.getByRole("button", { name: "New conversation" });
    if (await reset.count()) await reset.first().click();
    await page.getByRole("button", { name: new RegExp(item.label) }).click();
    const started = Date.now();
    const pending = page.waitForResponse(
      (r) =>
        r.url().endsWith("/api/v1/chat") && r.request().method() === "POST",
      { timeout: 140_000 },
    );
    await page.getByRole("textbox").press("Enter");
    const response = await pending;
    const body = await response.json();
    expect(response.status()).toBe(200);
    expect(body.status).toBe("answered");
    expect(body.evidence[0].tool_name).toBe(item.tool);
    const value = body.evidence[0].data[item.field];
    expect(Array.isArray(value) ? value.length : value).toBe(item.expected);
    expect(Date.parse(body.evidence[0].data.queried_at)).toBeGreaterThanOrEqual(
      started - 1000,
    );
    await expect(page.getByText(body.answer, { exact: true })).toBeVisible();
  }
});
