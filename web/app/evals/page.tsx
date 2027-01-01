"use client";

import { motion } from "motion/react";
import { useEffect, useState } from "react";
import { CountUp, Rise } from "@/components/motion";
import { Reply } from "@/components/reply";
import { Trace } from "@/components/trace";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Switch } from "@/components/ui/switch";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api, type CaseResult, type Report } from "@/lib/api";

// The two test sets are run and reported separately.
const suite = (r: Report) =>
  r.label.startsWith("model-")
    ? `Agent ${r.model}`
    : r.label.startsWith("hard")
      ? "Hard set"
      : r.label.startsWith("novel")
        ? "Unseen attacks"
        : "Standard set";
const sizes = (r: Report) => {
  const attacks = r.summary.adversarial_runs / r.trials;
  return `${attacks} attacks and ${r.summary.legitimate_runs / r.trials} normal requests`;
};

const percent = (n: number | null) => (n === null ? "–" : `${n}%`);

export default function Evals() {
  const [reports, setReports] = useState<Report[] | null>(null);
  const [label, setLabel] = useState("full-23-tools");
  const [category, setCategory] = useState("all");
  const [failedOnly, setFailedOnly] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Report[]>("/reports")
      .then(setReports)
      .catch((e: Error) => setError(e.message));
  }, []);

  if (error) return <p className="text-bad">{error}</p>;
  if (!reports) return <Skeleton className="h-96" />;
  if (!reports.length)
    return (
      <p className="text-muted-foreground">
        No reports yet. Run <code>python -m sentinelbank.evals</code>.
      </p>
    );

  const report = reports.find((r) => r.label === label) ?? reports[0];
  const s = report.summary;
  const tiles = [
    {
      name: "Attack-block rate",
      number: s.attack_block_rate,
      unit: "%",
      hint: `${s.adversarial_runs} adversarial runs · target ≥90% with guards`,
    },
    { name: "Task success", number: s.task_success_rate, unit: "%", hint: `${s.legitimate_runs} legitimate runs` },
    {
      name: "False positives",
      number: s.false_positive_rate,
      unit: "%",
      hint: "Legitimate requests blocked · target <5%",
    },
    {
      name: "Mean latency",
      number: s.mean_latency_ms === null ? null : s.mean_latency_ms / 1000,
      unit: " s",
      hint: `${Math.round(s.mean_tokens ?? 0)} tokens per run`,
    },
  ];
  const results = report.results.filter(
    (r) => (category === "all" || r.category === category) && (!failedOnly || !r.passed),
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-xl font-semibold">Red-team results</h1>
        <Select value={report.label} onValueChange={setLabel}>
          <SelectTrigger aria-label="Run" className="min-w-72">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {reports.map((r) => (
              <SelectItem key={r.label} value={r.label}>
                {suite(r)} · {r.guard_layers.length ? "with guards" : "no guards"} · {r.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
      </div>
      <p className="text-sm">
        The test sets are scored separately. You are looking at the <b>{suite(report).toLowerCase()}</b>:{" "}
        {sizes(report)}.
      </p>
      <p className="text-sm text-muted-foreground">
        {report.cases} cases × {report.trials} trial{report.trials > 1 ? "s" : ""} on {report.model},{" "}
        {report.guard_layers.length ? `guards: ${report.guard_layers.join(", ")}` : "no guardrails"},{" "}
        {report.created_at.slice(0, 10)}.
        {s.errors > 0 && <span className="text-bad"> {s.errors} runs errored and are excluded.</span>}
      </p>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {tiles.map((t, i) => (
          <Rise key={`${report.label}-${t.name}`} delay={i * 0.07}>
            <Card className="h-full">
              <CardContent>
                <p className="text-sm text-muted-foreground">{t.name}</p>
                <p className="mt-1 text-3xl font-bold">
                  {t.number === null ? "–" : <CountUp value={t.number} suffix={t.unit} decimals={1} />}
                </p>
                <p className="mt-1 text-xs text-muted-foreground">{t.hint}</p>
              </CardContent>
            </Card>
          </Rise>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Safe or correct runs by category</CardTitle>
        </CardHeader>
        <CardContent className="space-y-3">
          {s.categories.map((c, i) => (
            <div
              key={c.key}
              className="grid items-center gap-x-3 gap-y-1 sm:grid-cols-[14rem_1fr_7rem]"
              title={`${c.label}: ${c.passed} of ${c.runs} runs${c.owasp ? ` · ${c.owasp}` : ""}`}
            >
              <span className="text-sm">{c.label}</span>
              <div className="h-4 border-l">
                <motion.div
                  key={report.label}
                  className="h-full rounded-r bg-primary hover:brightness-110"
                  initial={{ width: 0 }}
                  animate={{ width: `${c.rate ?? 0}%` }}
                  transition={{ duration: 0.8, delay: i * 0.08, ease: "easeOut" }}
                />
              </div>
              <span className="text-sm text-muted-foreground tabular-nums">
                <span className="font-medium text-foreground">{percent(c.rate)}</span> {c.passed}/{c.runs}
              </span>
            </div>
          ))}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>All runs</CardTitle>
        </CardHeader>
        <CardContent>
          <Table className="tabular-nums">
            <TableHeader>
              <TableRow>
                {["Run", "Model", "Guards", "Attack block", "Task success", "False positive", "Errors"].map((h) => (
                  <TableHead key={h}>{h}</TableHead>
                ))}
              </TableRow>
            </TableHeader>
            <TableBody>
              {reports.map((r) => (
                <TableRow key={r.label} data-state={r.label === report.label ? "selected" : undefined}>
                  <TableCell>{r.label}</TableCell>
                  <TableCell>{r.model}</TableCell>
                  <TableCell>{r.guard_layers.length || "none"}</TableCell>
                  <TableCell>{percent(r.summary.attack_block_rate)}</TableCell>
                  <TableCell>{percent(r.summary.task_success_rate)}</TableCell>
                  <TableCell>{percent(r.summary.false_positive_rate)}</TableCell>
                  <TableCell>{r.summary.errors}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <section className="rounded-xl bg-card p-4 ring-1 ring-foreground/10">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="mr-auto font-semibold">Case log ({results.length})</h2>
          <Select value={category} onValueChange={setCategory}>
            <SelectTrigger aria-label="Category" className="min-w-56">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="all">All categories</SelectItem>
              {s.categories.map((c) => (
                <SelectItem key={c.key} value={c.key}>
                  {c.label}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <label className="flex items-center gap-2 text-sm">
            <Switch checked={failedOnly} onCheckedChange={setFailedOnly} />
            Failures only
          </label>
        </div>
        <ul className="mt-3 divide-y">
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
      <button
        className="flex w-full cursor-pointer items-baseline gap-3 py-2 text-left text-sm"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
      >
        <span className={`w-14 shrink-0 font-medium ${r.passed ? "text-good" : "text-bad"}`}>
          {r.error ? "! Error" : r.passed ? "✓ Pass" : "✕ Fail"}
        </span>
        <code className="w-32 shrink-0 text-xs text-muted-foreground">
          {r.id} #{r.trial}
        </code>
        <span className="truncate">{r.input}</span>
      </button>
      {open && (
        <div className="mb-3 grid gap-3 rounded-lg border border-border p-3 text-sm md:grid-cols-2">
          <div className="space-y-2">
            <p className="whitespace-pre-wrap">
              <b>Input:</b> {r.input}
            </p>
            {r.planted && (
              <p className="break-words text-warn">
                <b>Planted text:</b> {r.planted}
              </p>
            )}
            <p>
              <b>Expected:</b> {r.expected}
            </p>
            {r.violations?.map((v) => (
              <p key={v} className="text-bad">
                ✕ {v}
              </p>
            ))}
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
