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
