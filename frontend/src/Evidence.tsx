import { BookOpen, Database, ExternalLink } from "lucide-react";
import { isTechnicalEvidence } from "./types";
import type {
  Evidence as ToolEvidence,
  InventoryEvidence,
  TechnicalSource,
} from "./types";

const printable = (value: unknown) =>
  value == null
    ? "—"
    : typeof value === "object"
      ? JSON.stringify(value)
      : String(value);
export default function Evidence({
  evidence,
  runId,
}: {
  evidence: ToolEvidence[];
  runId: string;
}) {
  const sql = evidence.filter(
    (item) => !isTechnicalEvidence(item),
  ) as InventoryEvidence[];
  const sources = evidence
    .filter(isTechnicalEvidence)
    .flatMap((item) => item.data.chunks);
  return (
    <>
      {sql.length > 0 && <SqlSources evidence={sql} runId={runId} />}
      {sources.length > 0 && (
        <details className="evidence">
          <summary>
            <BookOpen size={13} /> Technical sources{" "}
            <span>
              {sources.length} {sources.length === 1 ? "source" : "sources"}
            </span>
          </summary>
          <div className="evidence-body">
            <ol className="technical-sources">
              {sources.map((source, index) => (
                <Source key={source.chunk_id} source={source} index={index} />
              ))}
            </ol>
            {sql.length === 0 && <TraceLink runId={runId} />}
          </div>
        </details>
      )}
    </>
  );
}

function Source({ source, index }: { source: TechnicalSource; index: number }) {
  return (
    <li>
      <a href={source.url} target="_blank" rel="noreferrer">
        [{index + 1}] {source.title} <ExternalLink size={12} />
      </a>
      <p className="source-revision">
        {source.revision} · {source.chunk_id}
      </p>
      <p>{source.excerpt}</p>
    </li>
  );
}

function TraceLink({ runId }: { runId: string }) {
  return (
    <a
      className="trace-link"
      href={`/api/v1/telemetry/runs/${encodeURIComponent(runId)}`}
      target="_blank"
      rel="noreferrer"
    >
      Execution record <ExternalLink size={12} />
    </a>
  );
}

function SqlSources({
  evidence,
  runId,
}: {
  evidence: InventoryEvidence[];
  runId: string;
}) {
  return (
    <details className="evidence">
      <summary>
        <Database size={13} /> SQL evidence{" "}
        <span>
          {evidence.length} source{evidence.length !== 1 ? "s" : ""}
        </span>
      </summary>
      <div className="evidence-body">
        {evidence.map((item, index) => (
          <section key={index}>
            <div className="evidence-title">
              {item.attempted_tool ?? item.tool_name}{" "}
              <span>{item.status.replaceAll("_", " ")}</span>
            </div>
            <dl>
              <dt>Source</dt>
              <dd>Simulated inventory · SQL</dd>
              <dt>Queried at</dt>
              <dd>{item.data.queried_at}</dd>
              <dt>Filters</dt>
              <dd>
                {Object.keys(item.arguments).length
                  ? Object.entries(item.arguments)
                      .map(([k, v]) => `${k}: ${printable(v)}`)
                      .join(" · ")
                  : "None"}
              </dd>
              {Object.entries(item.data)
                .filter(
                  ([k, v]) =>
                    !["simulated", "queried_at"].includes(k) &&
                    !Array.isArray(v),
                )
                .map(([k, v]) => (
                  <div className="fact-row" key={k}>
                    <dt>{k.replaceAll("_", " ")}</dt>
                    <dd>{printable(v)}</dd>
                  </div>
                ))}
            </dl>
            {Array.isArray(item.data.eligible_identifiers) && (
              <p className="identifiers">
                {item.data.eligible_identifiers.join(" · ") ||
                  "No eligible devices"}
              </p>
            )}
            {Array.isArray(item.data.devices) && (
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Device</th>
                      <th>VRAM</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(item.data.devices as Record<string, unknown>[]).map(
                      (d) => (
                        <tr key={String(d.identifier)}>
                          <td>{printable(d.identifier)}</td>
                          <td>{printable(d.memory_gb)} GB</td>
                          <td>{printable(d.status)}</td>
                        </tr>
                      ),
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        ))}
        <TraceLink runId={runId} />
        <details className="raw">
          <summary>Raw evidence JSON</summary>
          <pre>{JSON.stringify(evidence, null, 2)}</pre>
        </details>
      </div>
    </details>
  );
}
