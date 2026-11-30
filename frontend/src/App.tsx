import { lazy, Suspense, useEffect, useRef, useState } from "react";
import {
  ArrowUp,
  ArrowUpRight,
  CircleAlert,
  LoaderCircle,
  Plus,
  RotateCcw,
} from "lucide-react";
import { RequestFailure, sendMessage } from "./api";
import Evidence from "./Evidence";
import { restoreConversation, saveConversation } from "./storage";
import type { Conversation, Turn } from "./types";

const Dashboard = lazy(() => import("./Dashboard"));
const dashboardSelected = () => window.location.hash === "#dashboard";

const suggestions = [
  {
    label: "Explore inventory",
    text: "Which GPU models are in the inventory?",
    caption: "Models and VRAM per GPU",
  },
  {
    label: "Check availability",
    text: "Are two A100 GPUs available?",
    caption: "Can two A100s be allocated?",
  },
  {
    label: "Filter by memory",
    text: "List GPUs with at least 48 GB of memory.",
    caption: "Devices with at least 48 GB",
  },
  {
    label: "Available devices",
    text: "Which GPUs are available?",
    caption: "Free devices across models",
  },
];
const ended = (t?: Turn) =>
  ["session_unknown", "session_expired"].includes(t?.failure?.code ?? "");

export default function App() {
  const [dashboard, setDashboard] = useState(dashboardSelected);
  const [conversation, setConversation] =
    useState<Conversation>(restoreConversation);
  const [input, setInput] = useState("");
  const [storageOk, setStorageOk] = useState(true);
  const [clock, setClock] = useState(Date.now());
  const pendingRef = useRef(false);
  const wasPending = useRef(false);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const turns = conversation.turns;
  const last = turns.at(-1);
  const pending = turns.some((t) => t.state === "pending");
  const resetRequired = ended(last);
  const cooldown = Math.max(
    0,
    Math.ceil(((last?.failure?.retryAt ?? 0) - clock) / 1000),
  );
  const message = input.trim();

  useEffect(() => {
    const syncView = () => setDashboard(dashboardSelected());
    window.addEventListener("hashchange", syncView);
    return () => window.removeEventListener("hashchange", syncView);
  }, []);
  useEffect(() => {
    if (wasPending.current && !pending) inputRef.current?.focus();
    wasPending.current = pending;
  }, [pending]);
  useEffect(() => {
    setStorageOk(saveConversation(conversation));
  }, [conversation]);
  useEffect(() => {
    if (!last?.failure?.retryAt) return;
    const timer = setInterval(() => setClock(Date.now()), 500);
    return () => clearInterval(timer);
  }, [last?.failure?.retryAt]);
  useEffect(() => {
    if (!dashboard && turns.length)
      bottomRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [dashboard, turns]);

  async function send(question: string, retryId?: string) {
    question = question.trim();
    if (
      !question ||
      question.length > 2000 ||
      pendingRef.current ||
      resetRequired ||
      cooldown > 0
    )
      return;
    pendingRef.current = true;
    const id = retryId ?? crypto.randomUUID();
    setInput("");
    setConversation((previous) => ({
      ...previous,
      turns: retryId
        ? previous.turns.map((t) =>
            t.id === id ? { id, question, state: "pending" } : t,
          )
        : ([...previous.turns, { id, question, state: "pending" }].slice(
            -10,
          ) as Turn[]),
    }));
    try {
      const response = await sendMessage(question, conversation.sessionId);
      setConversation((previous) => ({
        sessionId: response.session_id,
        turns: previous.turns.map((t) =>
          t.id === id ? { ...t, state: "complete", response } : t,
        ),
      }));
    } catch (error) {
      const failure =
        error instanceof RequestFailure
          ? error.details
          : {
              code: "unexpected_error",
              message: "Something went wrong. Please retry.",
            };
      setConversation((previous) => ({
        ...previous,
        turns: previous.turns.map((t) =>
          t.id === id ? { ...t, state: "error", failure } : t,
        ),
      }));
    } finally {
      pendingRef.current = false;
    }
  }

  function reset() {
    if (pendingRef.current) return;
    setConversation({ turns: [] });
    setInput("");
    inputRef.current?.focus();
  }

  return (
    <div className="app-shell">
      <a className="skip-link" href={dashboard ? "#dashboard" : "#message"}>
        {dashboard ? "Skip to dashboard" : "Skip to message"}
      </a>
      <header className="topbar">
        <a
          className="brand"
          href="#assistant"
          onClick={(event) => {
            if (dashboard) return;
            event.preventDefault();
            inputRef.current?.focus();
          }}
          aria-label="GPU Assistant home"
        >
          <span className="brand-mark" aria-hidden="true">
            &gt;_
          </span>{" "}
          gpu-assistant
        </a>
        <nav className="topbar-nav" aria-label="Views">
          <a href="#assistant" aria-current={!dashboard ? "page" : undefined}>
            Assistant
          </a>
          <a href="#dashboard" aria-current={dashboard ? "page" : undefined}>
            Dashboard
          </a>
        </nav>
        <span className="simulated-badge">Simulated inventory</span>
      </header>
      {dashboard && (
        <Suspense
          fallback={
            <main id="dashboard" className="dashboard" role="status">
              Loading dashboard…
            </main>
          }
        >
          <Dashboard />
        </Suspense>
      )}
      <main
        id="assistant"
        className={turns.length ? "workspace has-history" : "workspace"}
        hidden={dashboard}
      >
        {!turns.length ? (
          <section className="welcome" aria-labelledby="welcome-title">
            <div className="section-label">
              <span aria-hidden="true">//</span> inventory console
            </div>
            <h1 id="welcome-title">
              GPU inventory
              <span className="title-cursor" aria-hidden="true">
                _
              </span>
            </h1>
            <p className="intro">
              Models, memory and availability.
              <br className="mobile-break" /> Ask in English or Portuguese.
            </p>
            <div className="suggestions">
              {suggestions.map(({ label, text, caption }, index) => (
                <button
                  key={label}
                  onClick={() => {
                    setInput(text);
                    inputRef.current?.focus();
                  }}
                >
                  <span className="suggestion-index" aria-hidden="true">
                    0{index + 1}
                  </span>
                  <span className="suggestion-copy">
                    <strong>{label}</strong>
                    <small>{caption}</small>
                  </span>
                  <ArrowUpRight
                    size={16}
                    className="card-arrow"
                    aria-hidden="true"
                  />
                </button>
              ))}
            </div>
          </section>
        ) : (
          <div
            className="thread"
            role="log"
            aria-label="Conversation"
            aria-live="polite"
          >
            <div className="thread-heading">
              <span>
                <span aria-hidden="true">//</span> conversation
              </span>
              <button
                className="text-button"
                disabled={pending}
                onClick={reset}
              >
                <Plus size={14} /> New conversation
              </button>
            </div>
            {turns.map((turn) => (
              <article className="turn" key={turn.id}>
                <div className="user-message">
                  <div className="message-role">
                    you <span aria-hidden="true">$</span>
                  </div>
                  <p>{turn.question}</p>
                </div>
                <div className="assistant-message">
                  <div className="message-role">
                    <span aria-hidden="true">&gt;</span> gpu-assistant
                  </div>
                  {turn.state === "pending" && (
                    <div className="loading" role="status">
                      <LoaderCircle size={16} className="spin" /> Running query…
                      <small>Local inference may take up to two minutes.</small>
                    </div>
                  )}
                  {turn.state === "complete" && turn.response && (
                    <>
                      <p className="answer">{turn.response.answer}</p>
                      {turn.response.evidence.length > 0 ? (
                        <Evidence
                          evidence={turn.response.evidence}
                          runId={turn.response.run_id}
                        />
                      ) : (
                        <p className="no-evidence">
                          No inventory query was executed.
                        </p>
                      )}
                    </>
                  )}
                  {(turn.state === "error" || turn.state === "interrupted") && (
                    <div className="error-box" role="alert">
                      <CircleAlert size={17} />
                      <div>
                        <p>
                          {turn.state === "interrupted"
                            ? "This request was interrupted when the page reloaded. The server may still be processing it. Wait before retrying."
                            : turn.failure?.message}
                        </p>
                        {(turn.failure?.requestId || turn.failure?.runId) && (
                          <details className="error-details">
                            <summary>Request details</summary>
                            {turn.failure.requestId && (
                              <small>Request: {turn.failure.requestId}</small>
                            )}
                            {turn.failure.runId && (
                              <small>Run: {turn.failure.runId}</small>
                            )}
                          </details>
                        )}
                        {turn.id === last?.id && !ended(turn) && (
                          <button
                            className="text-button"
                            disabled={pending || cooldown > 0}
                            onClick={() => void send(turn.question, turn.id)}
                          >
                            <RotateCcw size={13} />
                            {cooldown > 0
                              ? `Retry in ${cooldown}s`
                              : "Retry request"}
                          </button>
                        )}
                        {ended(turn) && (
                          <button
                            className="text-button"
                            disabled={pending}
                            onClick={reset}
                          >
                            <Plus size={13} /> New conversation
                          </button>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </article>
            ))}
          </div>
        )}
        <div className="composer-area">
          {!storageOk && (
            <p className="storage-warning" role="status">
              Tab storage is unavailable. This conversation will not survive a
              reload.
            </p>
          )}
          <form
            className={`composer ${pending ? "is-pending" : ""}`}
            onSubmit={(event) => {
              event.preventDefault();
              void send(input);
            }}
          >
            <label htmlFor="message" className="sr-only">
              Message
            </label>
            <span className="prompt-symbol" aria-hidden="true">
              &gt;
            </span>
            <textarea
              id="message"
              ref={inputRef}
              value={input}
              rows={2}
              disabled={pending || resetRequired}
              maxLength={2000}
              placeholder="Ask about your GPUs…"
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={(event) => {
                if (
                  event.key === "Enter" &&
                  !event.shiftKey &&
                  !event.nativeEvent.isComposing
                ) {
                  event.preventDefault();
                  void send(input);
                }
              }}
            />
            <button
              className="send"
              type="submit"
              aria-label="Send message"
              disabled={
                !message ||
                message.length > 2000 ||
                pending ||
                resetRequired ||
                cooldown > 0
              }
            >
              {pending ? (
                <LoaderCircle size={18} className="spin" />
              ) : (
                <ArrowUp size={20} />
              )}
            </button>
            <div className="composer-footer">
              <span className="keyboard-hint">
                Enter to send <span aria-hidden="true">·</span> Shift + Enter
                for a new line
              </span>
              <span>
                {input.length > 0 ? `${input.length}/2000` : "Read-only access"}
              </span>
            </div>
          </form>
          <div ref={bottomRef} />
        </div>
      </main>
    </div>
  );
}
