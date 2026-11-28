export interface InventoryEvidence {
  tool_name: string;
  attempted_tool?: string;
  arguments: Record<string, unknown>;
  source: string;
  status: string;
  data: Record<string, unknown> & { queried_at: string; simulated: true };
}
export interface TechnicalSource {
  chunk_id: string;
  title: string;
  url: string;
  revision: string;
  excerpt: string;
  similarity: number;
}

export interface TechnicalEvidence {
  tool_name: "search_technical_docs";
  source: "technical_corpus";
  status: "success";
  arguments: Record<string, unknown>;
  data: { queried_at: string; chunks: TechnicalSource[] };
}

export type Evidence = InventoryEvidence | TechnicalEvidence;

export function isTechnicalEvidence(
  evidence: Evidence,
): evidence is TechnicalEvidence {
  return evidence.tool_name === "search_technical_docs";
}

function isHttpsSource(url: unknown): boolean {
  if (typeof url !== "string") return false;
  try {
    const source = new URL(url);
    return source.protocol === "https:" && !source.username && !source.password;
  } catch {
    return false;
  }
}

function isTechnicalSource(source: unknown): source is TechnicalSource {
  if (!source || typeof source !== "object") return false;
  const chunk = source as Partial<TechnicalSource>;
  return (
    typeof chunk.chunk_id === "string" &&
    typeof chunk.title === "string" &&
    isHttpsSource(chunk.url) &&
    typeof chunk.revision === "string" &&
    typeof chunk.excerpt === "string" &&
    Number.isFinite(chunk.similarity)
  );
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
    response.evidence.every(isEvidence)
  );
}

function isEvidence(e: Evidence): boolean {
  if (
    !e ||
    typeof e !== "object" ||
    typeof e.tool_name !== "string" ||
    typeof e.status !== "string" ||
    !e.arguments ||
    typeof e.arguments !== "object" ||
    Array.isArray(e.arguments) ||
    !e.data ||
    typeof e.data !== "object" ||
    typeof e.data.queried_at !== "string"
  )
    return false;

  if (isTechnicalEvidence(e)) {
    return (
      e.source === "technical_corpus" &&
      e.status === "success" &&
      Array.isArray(e.data.chunks) &&
      e.data.chunks.every(isTechnicalSource)
    );
  }
  return (
    e.data.simulated === true &&
    (e.data.eligible_identifiers === undefined ||
      (Array.isArray(e.data.eligible_identifiers) &&
        e.data.eligible_identifiers.every((id) => typeof id === "string"))) &&
    (e.data.devices === undefined ||
      (Array.isArray(e.data.devices) &&
        e.data.devices.every(
          (device) =>
            device &&
            typeof device === "object" &&
            typeof device.identifier === "string" &&
            typeof device.memory_gb === "number" &&
            typeof device.status === "string",
        )))
  );
}
