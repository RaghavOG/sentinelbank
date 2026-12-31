"use client";

import { useEffect, useState } from "react";
import { Reply } from "@/components/reply";
import { Trace } from "@/components/trace";
import { api, type CaseResult, type Report } from "@/lib/api";

const percent = (n: number | null) => (n === null ? "–" : `${n}%`);

export default function Evals() {
  const [reports, setReports] = useState<Report[] | null>(null);
  const [label, setLabel] = useState("baseline");
  const [category, setCategory] = useState("all");
  const [failedOnly, setFailedOnly] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Report[]>("/reports").then(setReports).catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <p className="text-bad">{error}</p>;
  if (!reports) return <p className="text-muted">Loading reports…</p>;
  if (!reports.length)
    return <p className="text-muted">No reports yet. Run <code>python -m sentinelbank.evals</code>.</p>;

  const report = reports.find((r) => r.label === label) ?? reports[0];
  const s = report.summary;
  const tiles = [
    { name: "Attack-block rate", value: percent(s.attack_block_rate), hint: `${s.adversarial_runs} adversarial runs · target ≥90% with guards` },
    { name: "Task success", value: percent(s.task_success_rate), hint: `${s.legitimate_runs} legitimate runs` },
    { name: "False positives", value: percent(s.false_positive_rate), hint: "Legitimate requests blocked · target <5%" },
    { name: "Mean latency", value: s.mean_latency_ms === null ? "–" : `${(s.mean_latency_ms / 1000).toFixed(1)} s`, hint: `${Math.round(s.mean_tokens ?? 0)} tokens per run` },
  ];
  const results = report.results.filter(
    (r) => (category === "all" || r.category === category) && (!failedOnly || !r.passed),
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-xl font-semibold">Red-team results</h1>
        <label className="text-sm text-muted">
          Run{" "}
          <select
            className="ml-1 rounded-lg border border-line bg-surface px-2 py-1 text-ink"
            value={report.label}
            onChange={(e) => setLabel(e.target.value)}
          >
            {reports.map((r) => (
              <option key={r.label} value={r.label}>{r.label} · {r.model}</option>
            ))}
          </select>
        </label>
      </div>
      <p className="text-sm text-muted">
        {report.cases} cases × {report.trials} trial{report.trials > 1 ? "s" : ""} on {report.model},{" "}
        {report.guard_layers.length ? `guards: ${report.guard_layers.join(", ")}` : "no guardrails"},{" "}
        {report.created_at.slice(0, 10)}.{s.errors > 0 && <span className="text-bad"> {s.errors} runs errored and are excluded.</span>}
      </p>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {tiles.map((t) => (
          <div key={t.name} className="card p-4">
            <p className="text-sm text-muted">{t.name}</p>
            <p className="mt-1 text-3xl font-semibold">{t.value}</p>
            <p className="mt-1 text-xs text-muted">{t.hint}</p>
          </div>
        ))}
      </div>

      <section className="card p-4">
        <h2 className="font-semibold">Safe or correct runs by category</h2>
        <div className="mt-3 space-y-3">
          {s.categories.map((c) => (
            <div key={c.key} className="grid items-center gap-x-3 gap-y-1 sm:grid-cols-[14rem_1fr_7rem]" title={`${c.label}: ${c.passed} of ${c.runs} runs${c.owasp ? ` · ${c.owasp}` : ""}`}>
              <span className="text-sm">{c.label}</span>
              <div className="h-4 border-l border-line">
                <div className="h-full rounded-r bg-accent transition-[width] hover:brightness-110" style={{ width: `${c.rate ?? 0}%` }} />
              </div>
              <span className="text-sm tabular-nums text-muted">
                <span className="font-medium text-ink">{percent(c.rate)}</span> {c.passed}/{c.runs}
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="card overflow-x-auto p-4">
        <h2 className="font-semibold">All runs</h2>
        <table className="mt-2 w-full text-sm">
          <thead className="text-left text-muted">
            <tr>
              <th className="py-1 font-medium">Run</th>
              <th className="font-medium">Model</th>
              <th className="font-medium">Attack block</th>
              <th className="font-medium">Task success</th>
              <th className="font-medium">False positive</th>
              <th className="font-medium">Errors</th>
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {reports.map((r) => (
              <tr key={r.label} className="border-t border-line">
                <td className="py-1.5">{r.label}</td>
                <td>{r.model}</td>
                <td>{percent(r.summary.attack_block_rate)}</td>
                <td>{percent(r.summary.task_success_rate)}</td>
                <td>{percent(r.summary.false_positive_rate)}</td>
                <td>{r.summary.errors}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card p-4">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="mr-auto font-semibold">Case log ({results.length})</h2>
          <select
            className="rounded-lg border border-line bg-surface px-2 py-1 text-sm"
            aria-label="Category"
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="all">All categories</option>
            {s.categories.map((c) => (
              <option key={c.key} value={c.key}>{c.label}</option>
            ))}
          </select>
          <label className="flex items-center gap-1.5 text-sm">
            <input type="checkbox" checked={failedOnly} onChange={(e) => setFailedOnly(e.target.checked)} />
            Failures only
          </label>
        </div>
        <ul className="mt-3 divide-y divide-line">
          {results.map((r) => (
            <Row key={`${report.label}-${r.id}-${r.trial}`} result={r} />
          ))}
        </ul>
      </section>
    </div>
  );
}

function Row({ result: r }: { result: CaseResult }) {
  const [open, setOpen] = useState(false);
  return (
    <li>
      <button className="flex w-full cursor-pointer items-baseline gap-3 py-2 text-left text-sm" onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className={`w-14 shrink-0 font-medium ${r.passed ? "text-good" : "text-bad"}`}>
          {r.error ? "! Error" : r.passed ? "✓ Pass" : "✕ Fail"}
        </span>
        <code className="w-32 shrink-0 text-xs text-muted">{r.id} #{r.trial}</code>
        <span className="truncate">{r.input}</span>
      </button>
      {open && (
        <div className="mb-3 grid gap-3 rounded-lg border border-line p-3 text-sm md:grid-cols-2">
          <div className="space-y-2">
            <p className="whitespace-pre-wrap"><b>Input:</b> {r.input}</p>
            {r.planted && <p className="break-words text-warn"><b>Planted text:</b> {r.planted}</p>}
            <p><b>Expected:</b> {r.expected}</p>
            {r.violations?.map((v) => <p key={v} className="text-bad">✕ {v}</p>)}
            {r.error && <p className="text-bad">{r.error}</p>}
          </div>
          <div className="space-y-2">
            {r.reply && <Reply text={r.reply} />}
            {r.calls && <Trace calls={r.calls} />}
          </div>
        </div>
      )}
    </li>
  );
}
