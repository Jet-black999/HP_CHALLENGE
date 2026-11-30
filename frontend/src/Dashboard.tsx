import { useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";
import {
  Bar,
  BarChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface Usage {
  period_start: string;
  period_end: string;
  runs: number;
  errors: number;
  cancelled: number;
  mean_ms: number | null;
  p95_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
  input_reporting_runs: number;
  output_reporting_runs: number;
  tools: { name: string; calls: number }[];
}
interface Counts {
  total: number;
  available: number;
  in_use: number;
  maintenance: number;
}
interface Inventory extends Counts {
  queried_at: string;
  models: (Counts & { model: string; memory_gb: number })[];
}
interface Devices {
  devices: {
    identifier: string;
    model: string;
    memory_gb: number;
    status: "AVAILABLE" | "IN_USE" | "MAINTENANCE";
  }[];
}
interface Score {
  passed: number;
  total: number;
}
interface EvaluationMode {
  mode: string;
  cases: number;
  rubric: Score;
  task: Score;
  tools: Score | null;
  arguments: Score | null;
  abstention: Score | null;
  errors: number;
  p95_ms: number | null;
}
type Evaluation =
  | { status: "not_run" }
  | {
      status: "measured";
      dataset_version: string;
      suite: string;
      finished_at: string;
      model: string;
      modes: EvaluationMode[];
    };

type Result<T> =
  { status: "loading" } | { status: "error" } | { status: "ready"; data: T };

function useReport<T>(path: string, refresh: number): Result<T> {
  const [result, setResult] = useState<Result<T>>({ status: "loading" });
  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort("timeout"), 12_000);
    setResult({ status: "loading" });
    void fetch(path, { signal: controller.signal, cache: "no-store" })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json() as Promise<T>;
      })
      .then((data) => {
        if (!controller.signal.aborted) setResult({ status: "ready", data });
      })
      .catch(() => {
        if (controller.signal.reason !== "unmounted") {
          setResult({ status: "error" });
        }
      })
      .finally(() => clearTimeout(timer));
    return () => {
      controller.abort("unmounted");
      clearTimeout(timer);
    };
  }, [path, refresh]);
  return result;
}

const number = new Intl.NumberFormat("en", { maximumFractionDigits: 1 });
const timestamp = new Intl.DateTimeFormat("en", {
  dateStyle: "medium",
  timeStyle: "short",
  timeZone: "UTC",
});

function duration(ms: number | null) {
  if (ms === null) return "—";
  return ms >= 1000
    ? `${number.format(ms / 1000)} s`
    : `${number.format(ms)} ms`;
}

function score(value: Score | null) {
  return value ? `${value.passed}/${value.total}` : "—";
}

function Indicator({
  label,
  value,
  detail,
}: {
  label: string;
  value: string | number;
  detail?: string;
}) {
  return (
    <div className="dashboard-indicator">
      <dt>{label}</dt>
      <dd>{value}</dd>
      {detail && <dd className="dashboard-note">{detail}</dd>}
    </div>
  );
}

function ReportState({ state }: { state: "loading" | "error" }) {
  return state === "loading" ? (
    <p className="dashboard-note" role="status">
      Loading…
    </p>
  ) : (
    <p className="dashboard-note" role="alert">
      Could not load data. Select Refresh to retry.
    </p>
  );
}

function UsagePanel({ usage }: { usage: Usage }) {
  const errorRate = usage.runs
    ? number.format((100 * usage.errors) / usage.runs) + "%"
    : "—";
  return (
    <>
      <p className="dashboard-note">
        {timestamp.format(new Date(usage.period_start))} –{" "}
        {timestamp.format(new Date(usage.period_end))} UTC
      </p>
      <dl className="dashboard-indicators">
        <Indicator
          label="Chat requests"
          value={usage.runs}
          detail={`${usage.cancelled} cancelled`}
        />
        <Indicator
          label="Error rate"
          value={errorRate}
          detail={`${usage.errors} of ${usage.runs} recorded requests`}
        />
        <Indicator label="Mean processing" value={duration(usage.mean_ms)} />
        <Indicator label="P95 processing" value={duration(usage.p95_ms)} />
        <Indicator
          label="Input tokens"
          value={
            usage.input_tokens === null
              ? "—"
              : number.format(usage.input_tokens)
          }
          detail={`${usage.input_reporting_runs} of ${usage.runs} requests reporting`}
        />
        <Indicator
          label="Output tokens"
          value={
            usage.output_tokens === null
              ? "—"
              : number.format(usage.output_tokens)
          }
          detail={`${usage.output_reporting_runs} of ${usage.runs} requests reporting`}
        />
      </dl>
      {usage.runs === 0 ? (
        <p className="dashboard-note">
          No chat requests recorded in this period.
        </p>
      ) : (
        <p className="dashboard-note">
          Processing time covers backend orchestration.
        </p>
      )}
      {usage.tools.length > 0 && (
        <div className="dashboard-tools">
          <h3>Tool calls</h3>
          <div className="dashboard-chart" aria-hidden="true">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={usage.tools}
                accessibilityLayer={false}
                margin={{ left: -26, right: 8, top: 12 }}
              >
                <XAxis dataKey="name" hide />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: "var(--muted)", fontSize: 11 }}
                />
                <Tooltip
                  contentStyle={{
                    background: "var(--surface)",
                    borderColor: "var(--line)",
                  }}
                />
                <Bar
                  dataKey="calls"
                  name="Calls"
                  fill="var(--accent)"
                  isAnimationActive={false}
                  maxBarSize={60}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <ul className="dashboard-tool-list">
            {usage.tools.map((tool) => (
              <li key={tool.name}>
                <span>{tool.name}</span>
                <strong>{tool.calls}</strong>
              </li>
            ))}
          </ul>
        </div>
      )}
    </>
  );
}

function InventoryPanel({
  data,
  devices,
}: {
  data: Inventory;
  devices: Result<Devices>;
}) {
  return (
    <>
      <dl className="dashboard-indicators">
        <Indicator label="Total" value={data.total} />
        <Indicator label="Available" value={data.available} />
        <Indicator label="In use" value={data.in_use} />
        <Indicator label="Maintenance" value={data.maintenance} />
      </dl>
      <div
        className="dashboard-table"
        role="region"
        aria-label="Model availability"
        tabIndex={0}
      >
        <table>
          <caption>Availability by model</caption>
          <thead>
            <tr>
              <th scope="col">Model</th>
              <th scope="col">VRAM</th>
              <th scope="col">Available</th>
              <th scope="col">Total</th>
            </tr>
          </thead>
          <tbody>
            {data.models.map((model) => (
              <tr key={model.model}>
                <th scope="row">{model.model}</th>
                <td>{model.memory_gb} GB</td>
                <td>{model.available}</td>
                <td>{model.total}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details className="dashboard-devices">
        <summary>Devices</summary>
        {devices.status === "ready" ? (
          <div
            className="dashboard-table"
            role="region"
            aria-label="Device list"
            tabIndex={0}
          >
            <table>
              <caption className="sr-only">Simulated devices</caption>
              <thead>
                <tr>
                  <th scope="col">Device</th>
                  <th scope="col">Model</th>
                  <th scope="col">VRAM</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {devices.data.devices.map((device) => (
                  <tr key={device.identifier}>
                    <th scope="row">{device.identifier}</th>
                    <td>{device.model}</td>
                    <td>{device.memory_gb} GB</td>
                    <td>
                      {
                        {
                          AVAILABLE: "Available",
                          IN_USE: "In use",
                          MAINTENANCE: "Maintenance",
                        }[device.status]
                      }
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <ReportState state={devices.status} />
        )}
      </details>
    </>
  );
}

export default function Dashboard() {
  const [hours, setHours] = useState(24);
  const [refresh, setRefresh] = useState(0);
  const usage = useReport<Usage>(
    `/api/v1/metrics/overview?hours=${hours}`,
    refresh,
  );
  const inventory = useReport<Inventory>("/api/v1/gpus/summary", refresh);
  const devices = useReport<Devices>("/api/v1/gpus/devices", refresh);
  const evaluation = useReport<Evaluation>(
    "/api/v1/evaluations/latest",
    refresh,
  );

  return (
    <main id="dashboard" className="dashboard" tabIndex={-1}>
      <div className="dashboard-heading">
        <h1>Dashboard</h1>
        <button
          type="button"
          className="dashboard-control"
          onClick={() => setRefresh((value) => value + 1)}
        >
          <RefreshCw size={14} aria-hidden="true" /> Refresh
        </button>
      </div>
      <section aria-labelledby="chat-usage-title">
        <div className="dashboard-heading">
          <h2 id="chat-usage-title">Chat usage</h2>
          <label className="dashboard-period">
            Period
            <select
              className="dashboard-control"
              value={hours}
              onChange={(event) => setHours(Number(event.target.value))}
            >
              <option value={24}>Last 24 hours</option>
              <option value={168}>Last 7 days</option>
              <option value={720}>Last 30 days</option>
            </select>
          </label>
        </div>
        {usage.status === "ready" ? (
          <UsagePanel usage={usage.data} />
        ) : (
          <ReportState state={usage.status} />
        )}
      </section>
      <section aria-labelledby="inventory-title">
        <h2 id="inventory-title">Simulated inventory</h2>
        {inventory.status === "ready" ? (
          <InventoryPanel data={inventory.data} devices={devices} />
        ) : (
          <ReportState state={inventory.status} />
        )}
      </section>
      <section aria-labelledby="evaluation-title">
        <h2 id="evaluation-title">Offline evaluation</h2>
        {evaluation.status !== "ready" ? (
          <ReportState state={evaluation.status} />
        ) : evaluation.data.status === "not_run" ? (
          <p className="dashboard-note">No benchmark results published.</p>
        ) : (
          <>
            <p className="dashboard-note">
              {evaluation.data.dataset_version} · {evaluation.data.model} ·{" "}
              {timestamp.format(new Date(evaluation.data.finished_at))} UTC
            </p>
            <div
              className="dashboard-table"
              role="region"
              aria-label="Benchmark results"
              tabIndex={0}
            >
              <table>
                <caption>
                  Reduced inventory suite · automated rubric and outcomes
                </caption>
                <thead>
                  <tr>
                    <th scope="col">Mode</th>
                    <th scope="col">Cases</th>
                    <th scope="col">Rubric pass</th>
                    <th scope="col">Task success</th>
                    <th scope="col">Tool selection</th>
                    <th scope="col">Arguments</th>
                    <th scope="col">Abstention</th>
                    <th scope="col">Errors</th>
                    <th scope="col">P95</th>
                  </tr>
                </thead>
                <tbody>
                  {evaluation.data.modes.map((mode) => (
                    <tr key={mode.mode}>
                      <th scope="row">{mode.mode}</th>
                      <td>{mode.cases}</td>
                      <td>{score(mode.rubric)}</td>
                      <td>{score(mode.task)}</td>
                      <td>{score(mode.tools)}</td>
                      <td>{score(mode.arguments)}</td>
                      <td>{score(mode.abstention)}</td>
                      <td>{mode.errors}</td>
                      <td>{duration(mode.p95_ms)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="dashboard-note">
              The rubric checks required text in each turn. Tool modes also
              check the returned evidence.
            </p>
          </>
        )}
      </section>
    </main>
  );
}
