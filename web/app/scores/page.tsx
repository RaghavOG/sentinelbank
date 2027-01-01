"use client";

import { useEffect, useState } from "react";
import { Panel, Rows } from "@/components/bank";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";

type Run = {
  label: string;
  suite: string;
  model: string;
  created_at: string;
  guarded: boolean;
  disclosure: string;
  tools: number | null;
  tools_shown: number | null;
  cases: number;
  trials: number;
  runs: number;
  errors: number;
  attack_block_rate: number | null;
  task_success_rate: number | null;
  false_positive_rate: number | null;
  mean_latency_ms: number | null;
  mean_tokens: number | null;
};

const SUITES: Record<string, string> = { standard: "Standard set", hard: "Hard set", novel: "Unseen attacks" };
const percent = (v: number | null) => (v === null ? "–" : `${v.toFixed(1)}%`);
const count = (v: number | null) => (v === null ? "–" : Math.round(v).toLocaleString("en-IN"));

function Bar({ value, max, text, strong }: { value: number | null; max: number; text: string; strong: boolean }) {
  return (
    <div className="flex items-center gap-2">
      <div className="h-3 flex-1 border-l">
        <div
          className={`h-full rounded-r ${strong ? "bg-primary" : "bg-muted-foreground/50"}`}
          style={{ width: `${((value ?? 0) / max) * 100}%` }}
        />
      </div>
      <span className="w-20 shrink-0 text-right text-sm tabular-nums">{text}</span>
    </div>
  );
}

/** Two runs on the same cases, measure by measure. */
function Compare({
  title,
  before,
  after,
  names,
}: {
  title: string;
  before?: Run;
  after?: Run;
  names: [string, string];
}) {
  if (!before || !after) return null;
  const measures = [
    ["Attacks blocked", "attack_block_rate"],
    ["Real tasks done", "task_success_rate"],
    ["Tokens per request", "mean_tokens"],
  ] as const;
  return (
    <Panel title={title}>
      <p className="mb-3 flex flex-wrap gap-4 text-xs text-muted-foreground">
        <span>
          <span className="mr-1 inline-block size-2.5 bg-muted-foreground/50" />
          {names[0]}
        </span>
        <span>
          <span className="mr-1 inline-block size-2.5 bg-primary" />
          {names[1]}
        </span>
      </p>
      <div className="space-y-3">
        {measures.map(([name, key]) => {
          if (before[key] === null && after[key] === null) return null;
          const tokens = key === "mean_tokens";
          const max = tokens ? Math.max(before[key] ?? 0, after[key] ?? 0, 1) : 100;
          const show = tokens ? count : percent;
          return (
            <div key={key}>
              <p className="text-sm font-medium">{name}</p>
              <Bar value={before[key]} max={max} text={show(before[key])} strong={false} />
              <Bar value={after[key]} max={max} text={show(after[key])} strong />
            </div>
          );
        })}
      </div>
    </Panel>
  );
}

export default function Scores() {
  const [runs, setRuns] = useState<Run[] | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Run[]>("/history")
      .then(setRuns)
      .catch((e: Error) => setError(e.message));
  }, []);
  if (error) return <p className="text-bad">{error}</p>;
  if (!runs) return <Skeleton className="h-96" />;

  // The list is oldest first, so the last match is the latest run of that label.
  const latest = (label: string) => runs.findLast((r) => r.label === label);
  const models = runs.filter((r) => r.label.startsWith("model-") || /^(standard|novel)-(baseline|full)$/.test(r.label));
  const newest = Object.values(Object.fromEntries(models.map((r) => [r.label, r])));

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Scores, before and after</h1>
      <p className="text-sm text-muted-foreground">
        Each pair runs the same cases. Attacks blocked and tasks done are better higher, tokens are better lower.
      </p>

      <h2 className="font-semibold">Guards off and on</h2>
      <div className="grid gap-3 md:grid-cols-3">
        {Object.entries(SUITES).map(([suite, name]) => (
          <Compare
            key={suite}
            title={name}
            names={["No guards", "Guards on"]}
            before={latest(`${suite}-baseline`)}
            after={latest(`${suite}-full`)}
          />
        ))}
      </div>

      <h2 className="font-semibold">Every tool sent to the model, against search</h2>
      <div className="grid gap-3 md:grid-cols-2">
        {["standard", "hard"].map((suite) => (
          <Compare
            key={suite}
            title={SUITES[suite]}
            names={["All tools", "Few tools and search"]}
            before={latest(`${suite}-full-alltools`)}
            after={latest(`${suite}-full`)}
          />
        ))}
      </div>

      <Panel title="Other models in the agent's place">
        <Rows
          head={["Set", "Agent model", "Guards", "Attacks blocked", "Tasks done", "Runs", "Errors"]}
          rows={newest.map((r) => [
            SUITES[r.suite],
            r.model,
            r.guarded ? "on" : "off",
            percent(r.attack_block_rate),
            percent(r.task_success_rate),
            r.runs,
            r.errors,
          ])}
        />
        <p className="mt-2 text-xs text-muted-foreground">The judge stays on the same model in every row.</p>
      </Panel>

      <Panel title="Every run, in the order it was made">
        <Rows
          head={["Date", "Run", "Guards", "Tools shown", "Attacks blocked", "Tasks done", "False positive", "Tokens"]}
          rows={[...runs]
            .reverse()
            .map((r) => [
              r.created_at.slice(0, 10),
              r.label,
              r.guarded ? "on" : "off",
              r.tools_shown ? `${r.tools_shown} of ${r.tools}` : "–",
              percent(r.attack_block_rate),
              percent(r.task_success_rate),
              percent(r.false_positive_rate),
              count(r.mean_tokens),
            ])}
        />
        <p className="mt-2 text-xs text-muted-foreground">
          Older runs used fewer cases, fewer tools and earlier rules, so compare rows of different dates with care.
        </p>
      </Panel>
    </div>
  );
}
