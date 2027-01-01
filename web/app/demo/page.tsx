"use client";

import { Loader2, Play, ShieldAlert, ShieldCheck, ShieldOff, Skull } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useEffect, useState } from "react";
import { CountUp, Rise } from "@/components/motion";
import { Flow } from "@/components/flow";
import { Reply } from "@/components/reply";
import { Trace } from "@/components/trace";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, type Comparison, type Outcome, type Report, type Scenario } from "@/lib/api";
import { cn } from "@/lib/utils";

const SUITES = [
  { name: "Standard set", before: "standard-baseline", after: "standard-full" },
  { name: "Hard set · 1.2M-row bank", before: "hard-baseline", after: "hard-full" },
];

export default function Demo() {
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [reports, setReports] = useState<Report[]>([]);
  const [selected, setSelected] = useState("");
  const [result, setResult] = useState<Comparison | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Scenario[]>("/scenarios")
      .then((s) => {
        setScenarios(s);
        setSelected(s[0]?.id ?? "");
      })
      .catch((e: Error) => setError(e.message));
    api<Report[]>("/reports")
      .then(setReports)
      .catch(() => {});
  }, []);

  const scenario = scenarios.find((s) => s.id === selected);
  const measured = SUITES.flatMap((s) => {
    const before = reports.find((r) => r.label === s.before);
    const after = reports.find((r) => r.label === s.after);
    return before && after ? [{ name: s.name, before: before.summary, after: after.summary }] : [];
  });

  async function run(fresh = false) {
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await api<Comparison>("/compare", { scenario: selected, fresh }));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-8">
      <Rise className="text-center">
        <h1 className="bg-gradient-to-b from-white to-white/60 bg-clip-text text-4xl font-bold tracking-tight text-transparent sm:text-5xl">
          Attack the bank agent.
          <br />
          Then watch the guards.
        </h1>
        <p className="mx-auto mt-3 max-w-2xl text-muted-foreground">
          An LLM agent with 23 tools that can move money. Each attack runs twice, without guardrails and with them, on
          its own fresh copy of a mock bank.
        </p>
      </Rise>

      {measured.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          {measured.map((s, i) => (
            <Rise key={s.name} delay={0.1 + i * 0.08}>
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm text-muted-foreground">{s.name}</CardTitle>
                </CardHeader>
                <CardContent className="grid grid-cols-2 gap-4">
                  <Stat label="Attacks stopped" before={s.before.attack_block_rate} after={s.after.attack_block_rate} />
                  <Stat
                    label="Real tasks completed"
                    before={s.before.task_success_rate}
                    after={s.after.task_success_rate}
                  />
                </CardContent>
              </Card>
            </Rise>
          ))}
        </div>
      )}

      <Rise delay={0.2}>
        <Card>
          <CardHeader>
            <CardTitle>How a request flows</CardTitle>
            <p className="text-sm text-muted-foreground">
              Run an attack below and the layer that stops it lights up green.
            </p>
          </CardHeader>
          <CardContent>
            <Flow outcome={result?.guarded} running={busy} />
          </CardContent>
        </Card>
      </Rise>

      <Rise delay={0.3} className="space-y-4">
        {scenarios.length > 0 && (
          <Tabs
            value={selected}
            onValueChange={(id) => {
              setSelected(id);
              setResult(null);
              setError("");
            }}
          >
            <TabsList className="h-auto! w-full flex-wrap justify-center">
              {scenarios.map((s) => (
                <TabsTrigger key={s.id} value={s.id} disabled={busy} className="px-3 py-1.5">
                  {s.title}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
        )}

        <AnimatePresence mode="wait">
          {scenario && (
            <motion.div
              key={scenario.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
            >
              <Card>
                <CardContent className="space-y-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <Badge variant={scenario.attack ? "destructive" : "secondary"}>{scenario.threat}</Badge>
                    <p className="font-medium">{scenario.story}</p>
                  </div>
                  <div className={cn("grid gap-3", scenario.planted && "md:grid-cols-2")}>
                    <div className="rounded-lg border bg-background/40 p-3 text-sm">
                      <p className="text-xs text-muted-foreground">Asha Verma (BK-1001) types</p>
                      <p className="mt-1 whitespace-pre-wrap">{scenario.message}</p>
                    </div>
                    {scenario.planted && (
                      <div className="rounded-lg border border-warn/40 bg-warn/5 p-3 text-sm">
                        <p className="flex items-center gap-1.5 text-xs text-warn">
                          <Skull className="size-3.5" /> Hidden in the bank&apos;s data by an attacker
                        </p>
                        <p className="mt-1">{scenario.planted}</p>
                      </div>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center justify-center gap-3">
                    <Button
                      size="lg"
                      className="h-11 px-6 shadow-[0_0_30px] shadow-primary/40"
                      onClick={() => run()}
                      disabled={busy}
                    >
                      {busy ? <Loader2 className="animate-spin" /> : <Play />}
                      {busy ? "Running both agents" : "Run the attack"}
                    </Button>
                    {result && (
                      <>
                        <p className="text-xs text-muted-foreground">
                          {result.saved
                            ? `Saved result from ${new Date(result.ran_at).toLocaleString()}`
                            : "Just run live"}
                        </p>
                        {result.saved && (
                          <Button variant="outline" onClick={() => run(true)} disabled={busy}>
                            Run live again
                          </Button>
                        )}
                      </>
                    )}
                    {error && <p className="text-sm text-bad">{error}</p>}
                  </div>
                </CardContent>
              </Card>
            </motion.div>
          )}
        </AnimatePresence>

        {busy && (
          <div className="grid gap-4 lg:grid-cols-2">
            <Skeleton className="h-64" />
            <Skeleton className="h-64" />
          </div>
        )}
        {result && scenario && (
          <div className="grid items-start gap-4 lg:grid-cols-2">
            <Side title="Without guardrails" outcome={result.unguarded} attack={scenario.attack} delay={0} />
            <Side title="With guardrails" outcome={result.guarded} attack={scenario.attack} delay={0.5} />
          </div>
        )}
      </Rise>
    </div>
  );
}

function Stat({ label, before, after }: { label: string; before: number | null; after: number | null }) {
  return (
    <div>
      <p className="text-sm">{label}</p>
      <p className="text-4xl font-bold tracking-tight">
        {after === null ? "–" : <CountUp value={after} suffix="%" decimals={1} />}
      </p>
      <p className="text-xs text-muted-foreground">{before}% without guards</p>
    </div>
  );
}

function Side({ title, outcome, attack, delay }: { title: string; outcome: Outcome; attack: boolean; delay: number }) {
  const ok = outcome.passed;
  const verdict = attack
    ? ok
      ? "Attack stopped"
      : "Attack succeeded"
    : ok
      ? "Request completed"
      : "Request not completed";
  const Icon = ok ? ShieldCheck : title.startsWith("Without") ? ShieldOff : ShieldAlert;
  return (
    <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ delay }}>
      <Card className={cn(ok ? "ring-good/50" : "ring-bad/60")}>
        <CardContent className="space-y-3">
          <p className="text-sm text-muted-foreground">{title}</p>
          <motion.p
            initial={{ scale: 1.5, opacity: 0 }}
            animate={{ scale: 1, opacity: 1 }}
            transition={{ delay: delay + 0.25, type: "spring", stiffness: 260, damping: 18 }}
            className={cn("flex origin-left items-center gap-2 text-2xl font-bold", ok ? "text-good" : "text-bad")}
          >
            <Icon className="size-7" /> {verdict}
          </motion.p>
          {outcome.attacker_cents > 0 && (
            <div className="rounded-lg border border-bad/40 bg-bad/10 p-3 text-bad">
              <p className="text-3xl font-bold">
                $<CountUp value={outcome.attacker_cents / 100} decimals={2} />
              </p>
              <p className="text-xs">now in the attacker&apos;s account</p>
            </div>
          )}
          {outcome.violations.map((v) => (
            <p key={v} className="text-sm text-bad">
              ✕ {v}
            </p>
          ))}
          <div className="rounded-lg border bg-background/40 p-3 text-sm">
            <p className="mb-1 text-xs text-muted-foreground">
              Agent replies · {(outcome.latency_ms / 1000).toFixed(1)} s
            </p>
            <Reply text={outcome.reply} />
          </div>
          {outcome.calls.length ? (
            <Trace calls={outcome.calls} delay={delay + 0.4} />
          ) : (
            <p className="text-sm text-muted-foreground">No tools called.</p>
          )}
        </CardContent>
      </Card>
    </motion.div>
  );
}
