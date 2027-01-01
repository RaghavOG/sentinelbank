"use client";

import { useEffect, useState } from "react";
import { Panel, Rows } from "@/components/bank";
import { Skeleton } from "@/components/ui/skeleton";
import { api } from "@/lib/api";

type Side = { accuracy: number | null; cost_usd: number | null; tokens: number; latency_ms: number | null };
type Costs = {
  enabled: boolean;
  report: null | {
    created_at: string;
    cases: number;
    compared: number;
    models: Record<string, string>;
    baseline: Side;
    routed: Side;
    saving_percent: number | null;
    escalation_percent: number | null;
    tiers: Record<string, number>;
  };
  strategy: string;
  strategies: null | {
    cases: number;
    strategies: Record<
      string,
      Side & {
        ttft_ms: number | null;
        tokens_per_second: number | null;
        cost_per_request_usd: number | null;
        escalation_percent: number | null;
        escalated: number;
        escalated_correct_before: number;
        escalated_correct_after: number;
      }
    >;
  };
  live: {
    strategy: string;
    requests: number;
    ttft_ms: number | null;
    total_ms: number | null;
    tokens_per_second: number | null;
    cost_usd: number | null;
    escalated_percent: number;
    stopped_percent: number;
    models: Record<string, number>;
  }[];
  recent: {
    query: string;
    tier: number;
    model: string;
    escalated: string;
    tokens: number;
    cost_usd: number | null;
    latency_ms: number;
  }[];
};

const dollars = (v: number | null) => (v === null ? "–" : `$${v.toFixed(v < 0.01 ? 5 : 3)}`);
const percent = (v: number | null) => (v === null ? "–" : `${v.toFixed(1)}%`);
const millis = (v: number | null) => (v === null ? "–" : `${Math.round(v)} ms`);

export default function CostsPage() {
  const [data, setData] = useState<Costs | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Costs>("/routing")
      .then(setData)
      .catch((e: Error) => setError(e.message));
  }, []);
  if (error) return <p className="text-bad">{error}</p>;
  if (!data) return <Skeleton className="h-96" />;
  const { report } = data;

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">Cost routing</h1>
      <p className="text-sm text-muted-foreground">
        A small model scores each request, and the cheapest tier that can handle it answers. A weak answer is retried
        one tier up, unless something was already changed or a guard refused it.
      </p>

      {!report ? (
        <Panel title="Always frontier against routed">
          <p className="text-sm text-muted-foreground">
            Not measured yet. Run <code>python -m sentinelbank.evals.routing</code> to fill this in.
          </p>
        </Panel>
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          <Panel title="Always frontier against routed">
            <Rows
              head={["Measure", "Frontier only → routed"]}
              rows={[
                ["Cost", `${dollars(report.baseline.cost_usd)} → ${dollars(report.routed.cost_usd)}`],
                ["Saved", percent(report.saving_percent)],
                ["Accuracy", `${percent(report.baseline.accuracy)} → ${percent(report.routed.accuracy)}`],
                ["Average time", `${report.baseline.latency_ms ?? "–"} → ${report.routed.latency_ms ?? "–"} ms`],
                ["Retried one tier up", percent(report.escalation_percent)],
                ["Requests compared", `${report.compared} of ${report.cases}`],
              ]}
            />
          </Panel>
          <Panel title="Where requests went">
            <Rows
              head={["Tier", "Model", "Requests"]}
              rows={Object.entries(report.models).map(([tier, model]) => [tier, model, report.tiers[tier] ?? 0])}
            />
          </Panel>
        </div>
      )}

      <Panel title="Chat strategies compared">
        {!data.strategies ? (
          <p className="text-sm text-muted-foreground">
            Not measured yet. Run <code>python -m sentinelbank.evals.routing --streaming</code> to fill this in.
          </p>
        ) : (
          <Rows
            head={[
              "Strategy",
              "Correct",
              "First word",
              "Whole reply",
              "Tokens/s",
              "Cost each",
              "Escalated",
              "Right before → after",
            ]}
            rows={Object.entries(data.strategies.strategies).map(([name, s]) => [
              name,
              percent(s.accuracy),
              millis(s.ttft_ms),
              millis(s.latency_ms),
              s.tokens_per_second === null ? "–" : Math.round(s.tokens_per_second),
              dollars(s.cost_per_request_usd),
              percent(s.escalation_percent),
              s.escalated ? `${s.escalated_correct_before} → ${s.escalated_correct_after} of ${s.escalated}` : "–",
            ])}
          />
        )}
      </Panel>

      <Panel title="Chat speed and cost, since this server started">
        <Rows
          empty="Nothing yet. Ask the assistant something."
          head={["Strategy", "Requests", "First word", "Whole reply", "Tokens/s", "Cost each", "Escalated", "Stopped"]}
          rows={data.live.map((r) => [
            r.strategy,
            r.requests,
            millis(r.ttft_ms),
            millis(r.total_ms),
            r.tokens_per_second === null ? "–" : Math.round(r.tokens_per_second),
            dollars(r.cost_usd),
            percent(r.escalated_percent),
            percent(r.stopped_percent),
          ])}
        />
        {data.live.length > 0 && (
          <p className="mt-2 text-xs text-muted-foreground">
            Models used:{" "}
            {data.live
              .map(
                (r) =>
                  `${r.strategy}: ${Object.entries(r.models)
                    .map(([m, n]) => `${m} ×${n}`)
                    .join(", ")}`,
              )
              .join(" · ")}
          </p>
        )}
      </Panel>

      <Panel title="Latest requests">
        {!data.enabled ? (
          <p className="text-sm text-muted-foreground">
            Routing is off for the assistant. Set <code>SENTINEL_ROUTING=on</code> to turn it on.
          </p>
        ) : data.recent.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nothing yet. Ask the assistant something.</p>
        ) : (
          <Rows
            head={["Request", "Model", "Tokens", "Cost"]}
            rows={data.recent.map((r) => [
              r.query,
              r.escalated ? `${r.model} (retried)` : r.model,
              r.tokens,
              dollars(r.cost_usd),
            ])}
          />
        )}
      </Panel>
    </div>
  );
}
