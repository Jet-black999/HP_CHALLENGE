import { afterEach, describe, expect, it, vi } from "vitest";
import { sendMessage } from "./api";
afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("API client", () => {
  it("keeps request/run ids and Retry-After on capacity errors", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            error: { code: "inference_busy", request_id: "r1" },
            run_id: "run1",
          }),
          { status: 429, headers: { "Retry-After": "2" } },
        ),
      ),
    );
    await expect(sendMessage("A100?")).rejects.toMatchObject({
      details: {
        code: "inference_busy",
        requestId: "r1",
        runId: "run1",
        retryAt: expect.any(Number),
      },
    });
  });
  it.each([503, 504, 502])(
    "handles service/proxy failure %s without automatic retries",
    async (status) => {
      const fetcher = vi
        .fn()
        .mockResolvedValue(new Response("upstream unavailable", { status }));
      vi.stubGlobal("fetch", fetcher);
      await expect(sendMessage("A100?")).rejects.toMatchObject({
        details: { code: `http_${status}` },
      });
      expect(fetcher).toHaveBeenCalledTimes(1);
    },
  );
  it("handles a disconnected API", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
    await expect(sendMessage("A100?")).rejects.toMatchObject({
      details: { code: "network_error" },
    });
  });
});

it("reports the client deadline without retrying an unresolved request", async () => {
  vi.useFakeTimers();
  const fetcher = vi.fn().mockImplementation(
    (_url, options) =>
      new Promise((_resolve, reject) => {
        options.signal.addEventListener("abort", () =>
          reject(new DOMException("Aborted", "AbortError")),
        );
      }),
  );
  vi.stubGlobal("fetch", fetcher);
  const failure = expect(sendMessage("A100?")).rejects.toMatchObject({
    details: { code: "client_timeout" },
  });
  await vi.advanceTimersByTimeAsync(150_000);
  await failure;
  expect(fetcher).toHaveBeenCalledTimes(1);
});

it("rejects malformed evidence instead of handing it to the renderer", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          answer: "Invalid",
          session_id: "session",
          run_id: "run",
          status: "answered",
          evidence: [
            {
              tool_name: "search_gpu_devices",
              status: "success",
              arguments: {},
              data: {
                simulated: true,
                queried_at: "2026-11-25T20:00:00Z",
                devices: [null],
              },
            },
          ],
        }),
      ),
    ),
  );
  await expect(sendMessage("A100?")).rejects.toMatchObject({
    details: { code: "invalid_response" },
  });
});
