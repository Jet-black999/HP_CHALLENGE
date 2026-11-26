import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { RequestFailure, sendMessage } from "./api";
import { STORAGE_KEY } from "./storage";
import type { ChatResponse } from "./types";

vi.mock("./api", async (original) => ({
  ...(await original<typeof import("./api")>()),
  sendMessage: vi.fn(),
}));
const send = vi.mocked(sendMessage);
const response: ChatResponse = {
  answer: "Yes. 2 NVIDIA A100 are available in the simulated inventory.",
  session_id: "session-1",
  run_id: "run-1",
  status: "answered",
  evidence: [
    {
      tool_name: "check_availability",
      arguments: { model: "A100", quantity: 2 },
      status: "success",
      source: "simulated_inventory_sql",
      data: {
        queried_at: "2026-11-25T12:00:00Z",
        simulated: true,
        available: 2,
        eligible_identifiers: ["A100-01", "A100-02"],
      },
    },
  ],
};
beforeEach(() => {
  sessionStorage.clear();
  send.mockReset();
});

async function ask(question = "Are two A100 GPUs available?") {
  const user = userEvent.setup();
  await user.type(screen.getByRole("textbox", { name: "Message" }), question);
  await user.click(screen.getByRole("button", { name: "Send message" }));
  return user;
}

describe("Chat", () => {
  it("selects a suggestion, sends once, and exposes fresh evidence", async () => {
    send.mockResolvedValue(response);
    render(<App />);
    const user = userEvent.setup();
    await user.click(
      screen.getByRole("button", { name: /Check availability/ }),
    );
    expect(screen.getByRole("textbox")).toHaveValue(
      "Are two A100 GPUs available?",
    );
    await user.keyboard("{Enter}");
    await screen.findByText(response.answer);
    expect(send).toHaveBeenCalledExactlyOnceWith(
      "Are two A100 GPUs available?",
      undefined,
    );
    const details = screen.getByText("SQL evidence").closest("details")!;
    expect(details).not.toHaveAttribute("open");
    await user.click(screen.getByText("SQL evidence"));
    expect(details).toHaveAttribute("open");
    expect(screen.getByText("A100-01 · A100-02")).toBeVisible();
    expect(
      screen.getByRole("link", { name: "Execution record" }),
    ).toHaveAttribute("href", "/api/v1/telemetry/runs/run-1");
  });

  it("blocks duplicate sends while pending and restores the session on reload", async () => {
    let finish!: (value: ChatResponse) => void;
    send.mockImplementation(
      () =>
        new Promise((resolve) => {
          finish = resolve;
        }),
    );
    const view = render(<App />);
    await ask();
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    expect(
      screen.getByRole("button", { name: "New conversation" }),
    ).toBeDisabled();
    expect(screen.getByRole("status")).toHaveTextContent("Running query");
    finish(response);
    await screen.findByText(response.answer);
    view.unmount();
    render(<App />);
    expect(screen.getByText(response.answer)).toBeInTheDocument();
    send.mockResolvedValue({
      ...response,
      answer: "No. Only two.",
      run_id: "run-2",
    });
    await ask("And three?");
    await screen.findByText("No. Only two.");
    expect(send).toHaveBeenLastCalledWith("And three?", "session-1");
  });

  it("restores pending work as interrupted without resending", async () => {
    sessionStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({
        sessionId: "s1",
        turns: [{ id: "t1", question: "A100?", state: "pending" }],
      }),
    );
    render(<App />);
    expect(screen.getByRole("alert")).toHaveTextContent("interrupted");
    expect(send).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Retry request" })).toBeEnabled();
  });

  it("requires a new conversation after a server restart", async () => {
    send.mockRejectedValue(
      new RequestFailure({
        code: "session_unknown",
        message: "Start a new conversation.",
      }),
    );
    render(<App />);
    await ask();
    await screen.findByRole("alert");
    expect(screen.getByRole("textbox")).toBeDisabled();
    const user = userEvent.setup();
    await user.click(
      screen.getAllByRole("button", { name: "New conversation" })[0],
    );
    expect(screen.getByRole("textbox")).toBeEnabled();
    expect(
      JSON.parse(sessionStorage.getItem(STORAGE_KEY)!).sessionId,
    ).toBeUndefined();
  });

  it("respects manual cooldown and never retries automatically", async () => {
    send.mockRejectedValue(
      new RequestFailure({
        code: "inference_busy",
        message: "Model busy.",
        retryAt: Date.now() + 60_000,
      }),
    );
    render(<App />);
    await ask();
    const retry = await screen.findByRole("button", { name: /Retry in/ });
    expect(retry).toBeDisabled();
    expect(send).toHaveBeenCalledTimes(1);
  });

  it("supports multiline input, whitespace validation, and plain text output", async () => {
    send.mockResolvedValue({
      ...response,
      answer: "<img src=x onerror=alert(1)>",
    });
    render(<App />);
    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: "  " } });
    expect(screen.getByRole("button", { name: "Send message" })).toBeDisabled();
    const user = userEvent.setup();
    await user.clear(input);
    await user.type(input, "A100?{Shift>}{Enter}{/Shift}Please check.");
    expect(send).not.toHaveBeenCalled();
    expect(input).toHaveValue("A100?\nPlease check.");
    await user.keyboard("{Enter}");
    await screen.findByText("<img src=x onerror=alert(1)>");
    expect(document.querySelector("img")).toBeNull();
  });

  it("handles unavailable storage and malformed history", async () => {
    sessionStorage.setItem(STORAGE_KEY, "{bad-json");
    const spy = vi
      .spyOn(Storage.prototype, "setItem")
      .mockImplementation(() => {
        throw new Error("Disabled");
      });
    render(<App />);
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Tab storage is unavailable",
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "GPU inventory",
    );
    spy.mockRestore();
  });

  it("allows a manual retry of service failure using the same turn", async () => {
    send
      .mockRejectedValueOnce(
        new RequestFailure({
          code: "model_unavailable",
          message: "Model unavailable.",
        }),
      )
      .mockResolvedValue(response);
    render(<App />);
    const user = await ask();
    await user.click(
      await screen.findByRole("button", { name: "Retry request" }),
    );
    await screen.findByText(response.answer);
    expect(send).toHaveBeenCalledTimes(2);
    expect(screen.getAllByText("Are two A100 GPUs available?")).toHaveLength(1);
    await waitFor(() =>
      expect(
        JSON.parse(sessionStorage.getItem(STORAGE_KEY)!).turns,
      ).toHaveLength(1),
    );
  });
});

it("discards malformed nested evidence restored from tab storage", () => {
  sessionStorage.setItem(
    STORAGE_KEY,
    JSON.stringify({
      sessionId: response.session_id,
      turns: [
        {
          id: "broken",
          question: "A100?",
          state: "complete",
          response: {
            ...response,
            evidence: [
              {
                ...response.evidence[0],
                data: { ...response.evidence[0].data, devices: [null] },
              },
            ],
          },
        },
      ],
    }),
  );
  render(<App />);
  expect(screen.getByRole("heading", { name: "GPU inventory" })).toBeVisible();
  expect(send).not.toHaveBeenCalled();
});
