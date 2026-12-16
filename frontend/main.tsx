import { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  AreaChart,
  Area,
  Line,
  Tooltip,
  ResponsiveContainer,
  XAxis,
  YAxis,
  CartesianGrid,
  PieChart,
  Pie,
} from "recharts";
import {
  LayoutDashboard,
  ChartNoAxesCombined,
  Table2,
  Database,
  ChartSpline,
  CalendarDays,
  Layers,
  ArrowUpRight,
  Activity,
  ShieldCheck,
} from "lucide-react";
import "./style.css";
type Month = {
  month: string;
  volume: number;
  cards: number;
  deposits: number;
  baseline: number | null;
  delta: number | null;
  annual: number | null;
};
type Model = {
  model: string;
  phase: string;
  mae: number;
  rmse: number;
  bias: number;
  wape: number | null;
  n: number;
  forecast: number[];
  horizons: { mae: number }[];
};
type DataSet = {
  meta: {
    start: string;
    last: string;
    id: string;
    kind: string;
    as_of: string;
    sha256: string;
    accepted: number;
    source: number;
    missing_state: number;
    duplicate: number;
    excluded: number;
    rejected: number;
    missing_timely: number;
    taxonomy: string;
    end_exclusive: string;
  };
  issues: string[];
  months: Month[];
  groups: {
    issue: string;
    company: string;
    product: string;
    state: string;
    total: number;
    timely: number;
    known: number;
  }[];
  ranking: { issue: string; total: number; recent: number; previous: number }[];
  total: number;
  models: Model[];
  complete: boolean;
};
const nav = [
  "Executive overview",
  "Complaint explorer",
  "Product & issue trends",
  "Forecasting",
  "Data quality",
];
const icons = [
  LayoutDashboard,
  Table2,
  ChartNoAxesCombined,
  ChartSpline,
  Database,
];
const fmt = (n: number) =>
  n.toLocaleString("en-US", { maximumFractionDigits: 1 });
const period = (s: string) =>
  new Date(s.slice(0, 7) + "-01T00:00").toLocaleString("en-US", {
    month: "short",
    year: "numeric",
  });
const signed = (v: number | null) =>
  v === null ? "—" : (v > 0 ? "+" : "") + fmt(v);
function Table({
  headers,
  rows,
}: {
  headers: string[];
  rows: (string | number | null)[][];
}) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {headers.map((h) => (
              <th key={h}>{h}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((v, j) => (
                <td key={j}>{v ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
type Filters = { product: string; issue: string };
function Explorer({
  snapshot,
  product,
  issue,
}: Filters & { snapshot: string }) {
  const [search, setSearch] = useState("");
  const [offset, move] = useState(0);

  const [data, setData] = useState<{
    groups: DataSet["groups"];
    count: number;
  }>();
  const [error, fail] = useState(false);
  useEffect(() => {
    let live = true;
    setData(undefined);
    fail(false);
    const timer = setTimeout(
      () =>
        fetch(
          "/api/v1/groups?" +
            new URLSearchParams({
              snapshot,
              product,
              issue,
              search,
              offset: String(offset),
            }),
        )
          .then((r) => {
            if (!r.ok) throw Error();
            return r.json();
          })
          .then((x) => {
            if (live) setData(x);
          })
          .catch(() => {
            if (live) fail(true);
          }),
      180,
    );
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [search, offset, product, issue, snapshot]);
  const rows = data?.groups ?? [],
    count = data?.count ?? 0;
  return (
    <section>
      <h2>Complaint groups</h2>
      <input
        placeholder="Search company, state or issue"
        aria-label="Search groups"
        value={search}
        onChange={(e) => {
          setSearch(e.target.value);
          move(0);
        }}
      />
      {error ? (
        <p role="alert">Unable to retrieve groups. Refresh the page.</p>
      ) : !data ? (
        <p role="status">Loading…</p>
      ) : !count ? (
        <p>No matching groups</p>
      ) : (
        <>
          <Table
            headers={[
              "Company",
              "State",
              "Product",
              "Issue",
              "Volume",
              "Timely / known",
            ]}
            rows={rows.map((g) => [
              g.company,
              g.state,
              g.product,
              g.issue,
              fmt(g.total),
              g.timely + " / " + g.known,
            ])}
          />
          <footer>
            <button disabled={!offset} onClick={() => move(offset - 15)}>
              Previous
            </button>
            {count ? offset + 1 : 0}–{Math.min(count, offset + 15)} of {count}
            <button
              disabled={offset + 15 >= count}
              onClick={() => move(offset + 15)}
            >
              Next
            </button>
          </footer>
        </>
      )}
    </section>
  );
}
function Dashboard({
  d,
  page,
  product,
  issue,
}: Filters & { d: DataSet; page: number }) {
  const { months, meta: m } = d;
  if (page === 4)
    return (
      <section>
        <h2>
          {m.kind} snapshot · {m.as_of}
        </h2>
        <p>Full dataset · Taxonomy {m.taxonomy}</p>
        <Table
          headers={["Reconciliation", "Records"]}
          rows={Object.entries({
            Source: m.source,
            Accepted: m.accepted,
            Rejected: m.rejected,
            Duplicate: m.duplicate,
            Excluded: m.excluded,
            "Missing state (accepted)": m.missing_state,
            "Missing timely flag (accepted)": m.missing_timely,
          }).map(([k, v]) => [k, fmt(v)])}
        />
        <p>SHA-256 · {m.sha256}</p>
        <a href="/api/v1/quality">View JSON manifest</a>
      </section>
    );
  if (!months.length)
    return <section>No matching complaints. Clear the issue filter.</section>;
  const last = months[months.length - 1],
    cards = months.reduce((s, x) => s + x.cards, 0);
  const mix = [
    { name: "Credit cards", value: cards, fill: "#2563dc" },
    { name: "Checking & savings", value: d.total - cards, fill: "#0da698" },
  ];
  if (page === 1)
    return <Explorer snapshot={m.id} product={product} issue={issue} />;
  if (page === 3)
    return !d.models.length ? (
      <section>
        Forecasting needs 33 or more consecutive months and complete window
        coverage.
      </section>
    ) : (
      <>
        <section>
          <h2>Three-month outlook</h2>
          <p>Complaint counts · trained through {period(last.month)}</p>
          <Table
            headers={[
              "Baseline",
              ...[0, 1, 2].map((i) =>
                period(
                  new Date(
                    Date.UTC(
                      +m.end_exclusive.slice(0, 4),
                      +m.end_exclusive.slice(5, 7) - 1 + i,
                    ),
                  ).toISOString(),
                ),
              ),
            ]}
            rows={d.models
              .filter((x) => x.phase === "Holdout")
              .map((x) => [x.model, ...x.forecast])}
          />
        </section>
        <section>
          <h2>Chronological evaluation</h2>
          <p>
            Expanding validation from 24 months. Final six months scored in two
            successive three-month blocks.
          </p>
          <Table
            headers={[
              "Model",
              "Split",
              "N",
              "MAE",
              "RMSE",
              "Bias",
              "WAPE",
              "MAE +1 / +2 / +3",
            ]}
            rows={d.models.map((x) => [
              x.model,
              x.phase,
              x.n,
              fmt(x.mae),
              fmt(x.rmse),
              fmt(x.bias),
              x.wape === null ? null : fmt(x.wape * 100) + "%",
              x.horizons.map((h) => fmt(h.mae)).join(" / "),
            ])}
          />
          <p>
            Naive repeats the latest count. Seasonal naive repeats the same
            months last year. Positive bias means overprediction.
          </p>
        </section>
      </>
    );
  const trend = page === 2;
  return (
    <>
      {!d.complete && (
        <p>Gaps in coverage. Comparisons and forecasts unavailable.</p>
      )}
      <div className="metrics">
        {[
          ["Total complaints", fmt(d.total), "Selected period", Layers],
          ["Latest month", fmt(last.volume), period(last.month), CalendarDays],
          [
            "Month over month",
            d.complete ? signed(last.delta) : "—",
            "Change in complaints",
            ArrowUpRight,
          ],
          [
            "Year over year",
            d.complete ? signed(last.annual) : "—",
            "Same month last year",
            Activity,
          ],
        ].map(([title, value, caption, I]) => {
          const Icon = I as typeof Layers;
          return (
            <section key={String(title)}>
              <span>
                <Icon size={16} />
                {String(title)}
              </span>
              <strong>{String(value)}</strong>
              <small>{String(caption)}</small>
            </section>
          );
        })}
      </div>
      <div className="charts">
        <section>
          <h2>Monthly complaint volume</h2>
          <p className="legend">
            <i />
            {trend ? "Cards" : "Complaints"}
            {(trend || d.complete) && (
              <>
                <i />
                {trend ? "Deposits" : "Prior 3-month average"}
              </>
            )}
          </p>
          <ResponsiveContainer height={256} width="100%">
            <AreaChart data={months} margin={{ top: 10, right: 12, left: -12 }}>
              <defs>
                <linearGradient id="shade" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#2971ef" stopOpacity=".22" />
                  <stop offset="100%" stopColor="#2971ef" stopOpacity=".01" />
                </linearGradient>
              </defs>
              <CartesianGrid
                vertical={false}
                stroke="#e4eaf2"
                strokeDasharray="4 4"
              />
              <XAxis
                dataKey="month"
                tickFormatter={(s) => period(s).replace(" 20", " '")}
                minTickGap={30}
                axisLine={false}
                tickLine={false}
              />
              <YAxis tickLine={false} axisLine={false} />
              <Tooltip />
              <Area
                type="linear"
                dataKey={trend ? "cards" : "volume"}
                fill="url(#shade)"
                stroke="#2563dc"
                strokeWidth={2.5}
                isAnimationActive={false}
              />
              {(trend || d.complete) && (
                <Line
                  dataKey={trend ? "deposits" : "baseline"}
                  stroke="#0da698"
                  strokeWidth={2}
                  dot={false}
                  strokeDasharray={trend ? "" : "5 4"}
                  isAnimationActive={false}
                />
              )}
            </AreaChart>
          </ResponsiveContainer>
        </section>
        <section>
          <h2>Product mix</h2>
          <div className="ring">
            <PieChart width={210} height={210}>
              <Pie
                data={mix}
                dataKey="value"
                innerRadius={70}
                outerRadius={90}
                paddingAngle={2}
                isAnimationActive={false}
              />
            </PieChart>
            <div>
              <strong>{fmt(d.total)}</strong>
              <small>Complaints</small>
            </div>
          </div>
          {mix.map((x) => (
            <p className="mix" key={x.name}>
              <i style={{ background: x.fill }} />
              {x.name}
              <b>{fmt((100 * x.value) / d.total)}%</b>
            </p>
          ))}
        </section>
      </div>
      <section>
        <h2>Issues by volume</h2>
        <p>All selected months · recent activity in {period(last.month)}</p>
        <Table
          headers={[
            "Issue",
            "Complaints",
            "Share",
            "Latest month",
            "Monthly change",
          ]}
          rows={d.ranking.map((x) => [
            x.issue,
            fmt(x.total),
            fmt((x.total / d.total) * 100) + "%",
            d.complete ? x.recent : null,
            d.complete ? signed(x.recent - x.previous) : null,
          ])}
        />
      </section>
      {trend && (
        <section>
          <h2>Monthly detail</h2>
          <Table
            headers={["Month", "Cards", "Deposits", "Total"]}
            rows={months.map((x) => [x.month, x.cards, x.deposits, x.volume])}
          />
        </section>
      )}
    </>
  );
}
function App() {
  const [page, set] = useState(0),
    [product, choose] = useState("All"),
    [issue, select] = useState(""),
    [d, show] = useState<DataSet>(),
    [error, fail] = useState(false),
    [retry, refresh] = useState(0);
  useEffect(() => {
    let live = true;
    show(undefined);
    fail(false);
    fetch("/api/v1/overview?" + new URLSearchParams({ product, issue }))
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((data) => {
        if (live) show(data);
      })
      .catch(() => {
        if (live) fail(true);
      });
    return () => {
      live = false;
    };
  }, [product, issue, retry]);
  return (
    <>
      <aside>
        <div className="logo">
          <ChartNoAxesCombined size={32} />
          Complaint<em>IQ</em>
        </div>
        <label>WORKSPACE</label>
        {nav.map((n, i) => {
          const Icon = icons[i];
          return (
            <button
              key={n}
              aria-current={page === i ? "page" : undefined}
              onClick={() => set(i)}
            >
              <Icon size={18} />
              {n}
            </button>
          );
        })}
        <div className="foot">
          <ShieldCheck size={18} /> Consumer risk analytics
        </div>
      </aside>
      <main>
        <header>
          Intelligence workspace <span>/</span> {nav[page]}
          <b>{d ? d.meta.kind + " data" : "Connecting"}</b>
        </header>
        <article>
          <div className="heading">
            <h1>{nav[page]}</h1>
            {d && page !== 4 && (
              <span>
                <CalendarDays size={16} />
                {period(d.meta.start)} – {period(d.meta.last)}
              </span>
            )}
          </div>
          {page !== 4 && (
            <div className="filters">
              <select
                aria-label="Product"
                value={product}
                onChange={(e) => {
                  choose(e.target.value);
                  select("");
                }}
              >
                <option value="All">All products</option>
                <option value="Cards">Credit cards</option>
                <option value="Deposits">Checking & savings</option>
              </select>
              <select
                aria-label="Issue"
                value={issue}
                onChange={(e) => select(e.target.value)}
              >
                <option value="">All issues</option>
                {d?.issues.map((x) => (
                  <option key={x}>{x}</option>
                ))}
              </select>
              {(issue || product !== "All") && (
                <button
                  onClick={() => {
                    choose("All");
                    select("");
                  }}
                >
                  Reset filters
                </button>
              )}
            </div>
          )}
          {error ? (
            <section role="alert">
              Unable to load analytics.{" "}
              <button onClick={() => refresh(retry + 1)}>Retry</button>
            </section>
          ) : d ? (
            <Dashboard product={product} issue={issue} d={d} page={page} />
          ) : (
            <section role="status">Loading analytics…</section>
          )}
          <p>
            {d?.meta.kind === "Synthetic"
              ? "Synthetic demonstration only. "
              : ""}
            Counts reflect records in scope. Customer exposure and verified harm
            cannot be inferred.
          </p>
        </article>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
