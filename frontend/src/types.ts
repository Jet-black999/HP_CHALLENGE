export interface Evidence {
  tool_name: string;
  attempted_tool?: string;
  arguments: Record<string, unknown>;
  source: string;
  status: string;
  data: Record<string, unknown> & { queried_at: string; simulated: true };
}
export interface ChatResponse {
  answer: string;
  session_id: string;
  run_id: string;
  status: "answered" | "needs_clarification" | "no_data" | "unsupported";
  evidence: Evidence[];
}
export interface ChatFailure {
  code: string;
  message: string;
  requestId?: string;
  runId?: string;
  retryAt?: number;
}
export interface Turn {
  id: string;
  question: string;
  state: "pending" | "complete" | "error" | "interrupted";
  response?: ChatResponse;
  failure?: ChatFailure;
}
export interface Conversation {
  sessionId?: string;
  turns: Turn[];
}

export function isChatResponse(value: unknown): value is ChatResponse {
  if (!value || typeof value !== "object") return false;
  const response = value as Partial<ChatResponse>;
  return (
    typeof response.answer === "string" &&
    typeof response.session_id === "string" &&
    typeof response.run_id === "string" &&
    ["answered", "needs_clarification", "no_data", "unsupported"].includes(
      response.status ?? "",
    ) &&
    Array.isArray(response.evidence) &&
    response.evidence.every(
      (e) =>
        e &&
        typeof e === "object" &&
        typeof e.tool_name === "string" &&
        typeof e.status === "string" &&
        e.arguments &&
        typeof e.arguments === "object" &&
        !Array.isArray(e.arguments) &&
        e.data &&
        typeof e.data === "object" &&
        typeof e.data.queried_at === "string" &&
        e.data.simulated === true &&
        (e.data.eligible_identifiers === undefined ||
          (Array.isArray(e.data.eligible_identifiers) &&
            e.data.eligible_identifiers.every(
              (id) => typeof id === "string",
            ))) &&
        (e.data.devices === undefined ||
          (Array.isArray(e.data.devices) &&
            e.data.devices.every(
              (d) =>
                d &&
                typeof d === "object" &&
                typeof d.identifier === "string" &&
                typeof d.memory_gb === "number" &&
                typeof d.status === "string",
            ))),
    )
  );
}
