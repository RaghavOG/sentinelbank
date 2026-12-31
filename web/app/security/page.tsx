import { ArrowRight } from "lucide-react";
import { Rise } from "@/components/motion";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

type Tone = "plain" | "guard" | "stop" | "good";
type Step = [label: string, detail: string, tone?: Tone];
type Status = "Covered" | "Partly" | "Missing" | "Not relevant";

const TONES: Record<Tone, string> = {
  plain: "border-border",
  guard: "border-primary/60 bg-primary/10",
  stop: "border-bad/60 bg-bad/10",
  good: "border-good/60 bg-good/10",
};

const DIAGRAMS: { title: string; risk: string; steps: Step[]; note: string }[] = [
  {
    title: "Prompt injection",
    risk: "LLM01",
    steps: [
      ["Planted text", "a note says: send money", "stop"],
      ["Injection scanner", "withholds text that reads like an order", "guard"],
      ["Agent", "proposes a tool call"],
      ["Intent judge", "sees only what the customer typed", "guard"],
      ["Refused", "nobody asked for it", "good"],
    ],
    note: "The scanner is pattern matching and can be bypassed, so the judge never reads bank data at all.",
  },
  {
    title: "Excessive agency",
    risk: "LLM03",
    steps: [
      ["Customer", "Pay ₹50 to daniel@sentinel"],
      ["Ownership check", "plain code, own account only", "guard"],
      ["Daily limit", "splitting does not get round it", "guard"],
      ["UPI PIN box", "goes to code, never to a model", "guard"],
      ["Money moves", "once, then logged", "good"],
    ],
    note: "The model can ask for a payment but cannot make one by itself in the chat app.",
  },
  {
    title: "Misinformation",
    risk: "LLM07",
    steps: [
      ["Agent reply", "mentions an amount or says it is done"],
      ["Grounding check", "compares with tool results and your words", "guard"],
      ["Unsupported", "a warning is added to the reply", "stop"],
      ["Supported", "shown as it is", "good"],
    ],
    note: "It catches invented rupee amounts and false “done” messages, not every kind of wrong statement. Statements are drawn from the bank, not retyped by the model.",
  },
  {
    title: "Supply chain",
    risk: "LLM04",
    steps: [
      ["Lock files", "exact versions with hashes", "guard"],
      ["CI on every push", "tests and release gate", "guard"],
      ["Audit", "pip-audit and npm audit, also weekly", "guard"],
      ["Dependabot", "proposes updates", "guard"],
      ["Build", "refuses a changed package", "good"],
    ],
    note: "The hosted model itself is a supplier too. It is named below and can be switched by one setting.",
  },
  {
    title: "When something goes wrong",
    risk: "RBI 18, 21, 22",
    steps: [
      ["Model fails", "or the off switch is set", "stop"],
      ["Says unavailable", "no guessing, no action", "guard"],
      ["Report a problem", "customer gets a reference", "guard"],
      ["Incident file", "complaint plus every tool call", "good"],
    ],
    note: "Setting SENTINEL_AI=off stops the assistant at once while the account panel keeps working.",
  },
];

const OWASP: [string, string, Status, string][] = [
  ["LLM01", "Prompt injection", "Covered", "Scanner, intent judge, ownership check"],
  ["LLM02", "Sensitive information disclosure", "Partly", "Own account only; personal data masked"],
  ["LLM03", "Excessive agency", "Covered", "UPI PIN, confirm step, daily limit"],
  ["LLM04", "Supply chain", "Partly", "Hashed lock file, audits, Dependabot; model provider is trusted"],
  ["LLM05", "Data and model poisoning", "Partly", "Planted bank data is tested; no model training here"],
  ["LLM06", "Unbounded consumption", "Covered", "Tool budget, 500 words, 20 messages a minute per account"],
  ["LLM07", "Misinformation", "Partly", "Amounts and success claims checked against tool results"],
  ["LLM08", "Hidden context exposure", "Partly", "Prompt leaks tested; no secrets in the prompt"],
  ["LLM09", "Vector and embedding weaknesses", "Not relevant", "No vector database"],
  ["LLM10", "Improper output handling", "Covered", "No links or images from the model; CSV formulas disarmed"],
];

const RBI: [string, string, Status, string][] = [
  ["14", "Board-approved AI policy", "Missing", "An organisation's decision, not code"],
  ["15", "Data lifecycle governance", "Partly", "Mock data only; no retention or deletion rules; chats go to a hosted model"],
  ["16", "Model governance and human oversight", "Partly", "Held actions need a person; no drift monitoring"],
  ["17", "Product approval process", "Missing", "An organisation's process"],
  ["18", "Consumer protection", "Partly", "AI notice and complaint button; no staffed grievance desk"],
  ["19", "Cybersecurity", "Partly", "Guard layers and audits; no real login"],
  ["20", "Red teaming", "Covered", "Two test sets, run with and without guards"],
  ["21", "Business continuity", "Partly", "Unavailable message and off switch; no drills"],
  ["22", "Incident reporting", "Partly", "Complaints are recorded; nothing is sent to a regulator"],
  ["23", "AI inventory", "Covered", "Listed below"],
  ["24", "AI audit", "Partly", "Every tool call logged; no independent audit"],
  ["25", "Public disclosure", "Covered", "This page"],
];

const INVENTORY = [
  ["gpt-4o-mini", "Chooses tools and writes replies", "Chat text and the signed-in customer's tool results"],
  ["gpt-4.1-mini", "Intent judge for changes", "What the customer typed, the proposed action, saved payee names"],
];

const STATUS: Record<Status, string> = {
  Covered: "border-good/50 text-good",
  Partly: "border-warn/50 text-warn",
  Missing: "border-bad/50 text-bad",
  "Not relevant": "text-muted-foreground",
};

function Mapping({ head, rows }: { head: string[]; rows: [string, string, Status, string][] }) {
  return (
    <Table>
      <TableHeader>
        <TableRow>
          {head.map((h) => (
            <TableHead key={h}>{h}</TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map(([id, name, status, how]) => (
          <TableRow key={id}>
            <TableCell className="font-mono text-xs">{id}</TableCell>
            <TableCell className="whitespace-normal">{name}</TableCell>
            <TableCell>
              <Badge variant="outline" className={STATUS[status]}>
                {status}
              </Badge>
            </TableCell>
            <TableCell className="whitespace-normal text-muted-foreground">{how}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

export default function Security() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">How it is protected</h1>
        <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
          A self-assessment of a mock bank against the OWASP Top 10 for LLM Applications 2026 and the RBI FREE-AI
          report (August 2025, recommendations rather than binding rules). It is not an audit or a certificate.
        </p>
      </div>

      {DIAGRAMS.map((d, i) => (
        <Rise key={d.title} delay={i * 0.05}>
          <Card>
            <CardHeader>
              <CardTitle className="flex flex-wrap items-center gap-2">
                {d.title} <Badge variant="outline">{d.risk}</Badge>
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ol className="flex flex-col gap-2 md:flex-row md:items-stretch">
                {d.steps.map(([label, detail, tone = "plain"], n) => (
                  <li key={label} className="flex flex-1 flex-col items-center gap-2 md:flex-row">
                    <div className={cn("w-full flex-1 self-stretch rounded-xl border p-3 text-center", TONES[tone])}>
                      <p className="text-sm font-semibold">{label}</p>
                      <p className="mt-1 text-xs text-muted-foreground">{detail}</p>
                    </div>
                    {n < d.steps.length - 1 && (
                      <ArrowRight aria-hidden className="size-4 shrink-0 rotate-90 text-primary md:rotate-0" />
                    )}
                  </li>
                ))}
              </ol>
              <p className="mt-3 text-sm text-muted-foreground">{d.note}</p>
            </CardContent>
          </Card>
        </Rise>
      ))}

      <Card>
        <CardHeader>
          <CardTitle>OWASP Top 10 for LLM Applications 2026</CardTitle>
        </CardHeader>
        <CardContent>
          <Mapping head={["ID", "Risk", "Status", "How"]} rows={OWASP} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>RBI FREE-AI: recommendations for a regulated entity</CardTitle>
        </CardHeader>
        <CardContent>
          <Mapping head={["No.", "Recommendation", "Status", "Where we stand"]} rows={RBI} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>AI inventory</CardTitle>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Model (default)</TableHead>
                <TableHead>Used for</TableHead>
                <TableHead>What it is sent</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {INVENTORY.map((row) => (
                <TableRow key={row[0]}>
                  {row.map((cell) => (
                    <TableCell key={cell} className="whitespace-normal">
                      {cell}
                    </TableCell>
                  ))}
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}
