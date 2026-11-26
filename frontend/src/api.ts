import type { ChatFailure, ChatResponse } from "./types";
import { isChatResponse } from "./types";

export class RequestFailure extends Error {
  details: ChatFailure;
  constructor(details: ChatFailure) {
    super(details.message);
    this.details = details;
  }
}

export async function sendMessage(
  message: string,
  sessionId?: string,
): Promise<ChatResponse> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 150_000);
  try {
    const result = await fetch("/api/v1/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        ...(sessionId ? { session_id: sessionId } : {}),
      }),
      signal: controller.signal,
    });
    const body = await result.json().catch(() => null);
    if (!result.ok) {
      const code =
        typeof body?.error?.code === "string"
          ? body.error.code
          : `http_${result.status}`;
      const messages: Record<string, string> = {
        session_unknown:
          "This conversation ended on the server. Start a new conversation.",
        session_expired: "This conversation expired. Start a new conversation.",
        session_busy:
          "A request is still running in this conversation. Wait, then retry.",
        inference_busy: "The local model is busy. Wait, then retry.",
        session_capacity:
          "The server has reached its conversation limit. Wait, then retry.",
        model_unavailable:
          "The local model is unavailable. Check Ollama and the configured model, then retry.",
        database_unavailable:
          "The inventory database is unavailable. Restore the database, then retry.",
        chat_timeout:
          "The local model exceeded its deadline. Wait, then retry.",
      };
      const retry = Number(result.headers.get("Retry-After"));
      throw new RequestFailure({
        code,
        message:
          messages[code] ??
          (result.status === 503
            ? "A service is unavailable. Check the API and retry."
            : "The request failed. Check the API and retry."),
        requestId:
          typeof body?.error?.request_id === "string"
            ? body.error.request_id
            : undefined,
        runId: typeof body?.run_id === "string" ? body.run_id : undefined,
        retryAt:
          result.status === 429 && retry > 0
            ? Date.now() + retry * 1000
            : undefined,
      });
    }
    if (!isChatResponse(body)) {
      throw new RequestFailure({
        code: "invalid_response",
        message:
          "The API returned an invalid response. Check the backend and retry.",
      });
    }
    return body as ChatResponse;
  } catch (error) {
    if (error instanceof RequestFailure) throw error;
    throw new RequestFailure({
      code: controller.signal.aborted ? "client_timeout" : "network_error",
      message: controller.signal.aborted
        ? "The request timed out. It may still be running on the server. Wait before retrying."
        : "Cannot reach the API. Check the connection and retry.",
    });
  } finally {
    clearTimeout(timeout);
  }
}
