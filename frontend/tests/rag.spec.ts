import { expect, test } from "@playwright/test";

test("mixed answer exposes both evidence types and restores from tab history", async ({
  page,
}) => {
  test.skip(
    process.env.RAG_TEST !== "1",
    "Requires the live D04 corpus and models.",
  );
  await page.goto("/");
  const input = page.getByRole("textbox", { name: "Message" });
  await input.fill("Existem duas A100 disponíveis?");
  await input.press("Enter");
  const inventoryOnly = page.getByText("Sim. Há 2 NVIDIA A100", {
    exact: false,
  });
  await expect(inventoryOnly).toBeVisible({ timeout: 130_000 });
  const question =
    "Quais GPUs disponíveis com pelo menos 48 GB posso considerar para inferência?";
  await input.fill(question);
  const pending = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/v1/chat") &&
      response.request().method() === "POST",
    { timeout: 130_000 },
  );
  await input.press("Enter");
  const response = await pending;
  expect(response.ok()).toBe(true);
  const body = await response.json();
  expect(body.evidence.map((item: { source: string }) => item.source)).toEqual([
    "simulated_inventory_sql",
    "technical_corpus",
  ]);
  await expect(
    page.getByText("Candidatas no inventário simulado:", { exact: false }),
  ).toBeVisible();
  await page.getByText("SQL evidence", { exact: false }).last().click();
  await expect(page.getByRole("table")).toBeVisible();
  await page.getByText("Technical sources", { exact: false }).click();
  const l40s = page.getByRole("link", { name: /NVIDIA L40S GPU/ });
  await expect(l40s).toBeVisible();
  await expect(l40s).toHaveAttribute(
    "href",
    "https://www.nvidia.com/en-us/data-center/l40s/",
  );
  await page.reload();
  await expect(page.getByText(question, { exact: true })).toBeVisible();
  await expect(inventoryOnly).toBeVisible();
  await page.getByText("Technical sources", { exact: false }).click();
  await expect(l40s).toBeVisible();
});
