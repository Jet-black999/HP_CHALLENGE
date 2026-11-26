import type { Conversation, Turn } from "./types";
import { isChatResponse } from "./types";
export const STORAGE_KEY = "gpu-assistant.conversation.v1";
const empty = (): Conversation => ({ turns: [] });
export function restoreConversation(): Conversation {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORAGE_KEY) ?? "null");
    if (
      !saved ||
      !Array.isArray(saved.turns) ||
      saved.turns.length > 10 ||
      (saved.sessionId != null && typeof saved.sessionId !== "string")
    )
      return empty();
    // Storage is untrusted; reject malformed entries rather than crashing the UI.
    for (const t of saved.turns) {
      if (
        !t ||
        typeof t.id !== "string" ||
        typeof t.question !== "string" ||
        t.question.length > 2000 ||
        !["pending", "complete", "error", "interrupted"].includes(t.state)
      )
        return empty();
      if (t.state === "complete" && !isChatResponse(t.response)) return empty();
      if (
        t.state === "error" &&
        (!t.failure ||
          typeof t.failure.code !== "string" ||
          typeof t.failure.message !== "string")
      )
        return empty();
    }
    return {
      sessionId: saved.sessionId,
      turns: saved.turns.map((t: Turn) =>
        t.state === "pending" ? { ...t, state: "interrupted" } : t,
      ),
    };
  } catch {
    return empty();
  }
}
export function saveConversation(conversation: Conversation): boolean {
  try {
    sessionStorage.setItem(
      STORAGE_KEY,
      JSON.stringify({ ...conversation, turns: conversation.turns.slice(-10) }),
    );
    return true;
  } catch {
    return false;
  }
}
