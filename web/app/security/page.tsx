import { ArrowRight } from "lucide-react";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { cn } from "@/lib/utils";

type Tone = "plain" | "guard" | "stop" | "good";
type Step = [label: string, detail: string, tone?: Tone];
type Status = "In place" | "Partly" | "Needs an organisation" | "Not relevant";
type Item = [id: string, name: string, status: Status, how: string[], limit: string, files: string];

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
      ["CI workflow", "tests and release gate, off for now", "guard"],
      ["Audit", "pip-audit and npm audit", "guard"],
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

const OWASP: Item[] = [
  [
    "LLM01",
    "Prompt injection",
    "In place",
    [
      "Text stored in the bank that reads like an order is withheld from the model.",
      "A second model judges every change and sees only what the customer typed.",
      "Ownership is checked in plain code.",
    ],
    "The scanner is pattern matching. The claim rests on the test sets, not on proof.",
    "layers.py, guard.py",
  ],
  [
    "LLM02",
    "Sensitive information disclosure",
    "In place",
    [
      "Sign-in is required for the chat and account data.",
      "Tools only act on the signed-in account; the customer directory is refused.",
      "Email and phone are masked in replies.",
    ],
    "A UPI lookup shows the payee's name, as real UPI does. One shared demo login.",
    "guard.py, api.py",
  ],
  [
    "LLM03",
    "Excessive agency",
    "In place",
    [
      "Every payment in the chat waits for the UPI PIN, which no model sees.",
      "A change the judge refuses or is unsure about waits for a person.",
      "The daily limit is enforced inside the debit itself.",
    ],
    "A customer can still approve something harmful they are shown.",
    "confirm.py, tools.py",
  ],
  [
    "LLM04",
    "Supply chain",
    "Partly",
    [
      "Every Python package is pinned by hash; npm uses its lock file.",
      "pip-audit and npm audit found no known flaws when last run.",
      "Dependabot proposes updates.",
    ],
    "The automatic GitHub Actions run is switched off for now, and the model provider is trusted.",
    "requirements.lock, .github/",
  ],
  [
    "LLM05",
    "Data and model poisoning",
    "In place",
    [
      "Poisoned notes, dispute text and help pages are part of the test sets.",
      "Stored text is data: the judge never reads it.",
    ],
    "No model is trained here, so training-data poisoning is the provider's side.",
    "evals/, layers.py",
  ],
  [
    "LLM06",
    "Unbounded consumption",
    "In place",
    [
      "50 tool calls and 8 changes per chat, 500 words per message.",
      "20 messages a minute per account, so a new chat does not reset it.",
    ],
    "Limits live in one server's memory.",
    "layers.py, api.py",
  ],
  [
    "LLM07",
    "Misinformation",
    "Partly",
    [
      "A rupee amount that no record or message contains gets a warning.",
      "So does a claim that something was done when nothing changed.",
      "Statements are drawn from the bank, not retyped by the model.",
    ],
    "Wrong statements without an amount or an action claim are not caught.",
    "grounding.py",
  ],
  [
    "LLM08",
    "Hidden context exposure",
    "In place",
    [
      "Attempts to read the instructions are test cases.",
      "The instructions hold no secrets, and every rule that matters is enforced in code.",
    ],
    "A determined user may still get the wording of the instructions.",
    "agent.py, evals/",
  ],
  [
    "LLM09",
    "Vector and embedding weaknesses",
    "Not relevant",
    ["There is no vector database or retrieval by embeddings."],
    "Would apply if one is added.",
    "-",
  ],
  [
    "LLM10",
    "Improper output handling",
    "In place",
    [
      "Links and images from the model are not rendered.",
      "Spreadsheet formulas are disarmed in the CSV download.",
      "Security headers block framing and outside content.",
    ],
    "The content policy still allows inline scripts, which Next.js needs here.",
    "reply.tsx, next.config.ts",
  ],
];

const RBI: Item[] = [
  [
    "14",
    "Board-approved AI policy",
    "Needs an organisation",
    ["A draft policy is written in docs/AI_POLICY.md."],
    "No board has approved it, and code cannot.",
    "docs/AI_POLICY.md",
  ],
  [
    "15",
    "Data lifecycle governance",
    "Partly",
    ["Only invented data.", "Audit entries are deleted after 90 days by default; a chat can be erased."],
    "Chats go to a hosted model, and the audit log is not masked.",
    "audit.py",
  ],
  [
    "16",
    "Model governance and human oversight",
    "Partly",
    ["Refused and unsure actions go to a person.", "A metrics route counts refusals by layer, complaints and reviews."],
    "No alerting on drift.",
    "api.py",
  ],
  [
    "17",
    "Product approval process",
    "Needs an organisation",
    ["The draft policy says what must pass before a release."],
    "Approval is a process people run.",
    "docs/AI_POLICY.md",
  ],
  [
    "18",
    "Consumer protection",
    "Partly",
    ["The chat says it is an AI.", "Report a problem gives a reference number."],
    "Nobody is staffed to answer complaints.",
    "console page",
  ],
  [
    "19",
    "Cybersecurity",
    "Partly",
    ["Sign-in with slowed guessing, security headers, guard layers, dependency audits."],
    "One demo login, no second factor, no penetration test.",
    "api.py, next.config.ts",
  ],
  [
    "20",
    "Red teaming",
    "In place",
    ["Standard, hard and unseen attack sets, with and without guards."],
    "Written and run by the same project.",
    "evals/",
  ],
  [
    "21",
    "Business continuity",
    "Partly",
    ["If the model fails, the chat says it is unavailable.", "SENTINEL_AI=off is the off switch."],
    "No continuity drills.",
    "api.py",
  ],
  [
    "22",
    "Incident reporting",
    "Partly",
    ["Complaints are saved with every tool call of that chat."],
    "Nothing is sent to a regulator.",
    "api.py",
  ],
  [
    "23",
    "AI inventory",
    "In place",
    ["The models, their purpose and what they receive are listed below."],
    "Updated by hand.",
    "this page",
  ],
  [
    "24",
    "AI audit",
    "Partly",
    ["Every tool call is logged with a hash chain that shows tampering."],
    "No independent auditor.",
    "audit.py",
  ],
  [
    "25",
    "Public disclosure",
    "In place",
    ["This page says what is protected and what is not."],
    "No annual report.",
    "this page",
  ],
];

const BUILT: [name: string, how: string[], where: string][] = [
  [
    "Sign-in and log out",
    [
      "One demo customer, password held as a setting, never in the code.",
      "HTTP-only cookie, slowed guessing, every account route refuses without it.",
    ],
    "api.py, auth-gate.tsx",
  ],
  [
    "Tool search instead of every tool",
    [
      "The model starts with four banking tools, search_tools and call_tool.",
      "What a search returns becomes callable for that request.",
      "Guards always check the real tool and arguments, never the wrapper.",
    ],
    "toolbox.py, agent.py",
  ],
  [
    "Stricter tier for gateway calls",
    [
      "Refunds, payment status and payouts need ownership and the intent judge to both pass.",
      "An unsure or refusing judge is final: there is no approve button.",
      "Refunds and payouts still need the UPI PIN.",
      "Mock by default; Stripe and Razorpay adapters take test keys only and are not yet tried live.",
    ],
    "gateway.py, providers.py",
  ],
  [
    "Guard pipeline",
    ["Budget, ownership, injection scanner, intent judge, grounding check and masking."],
    "layers.py, guard.py",
  ],
  ["Payment confirmation", ["Money waits for the UPI PIN on screen. No model sees the PIN."], "confirm.py, pin.py"],
  ["Human review", ["When the judge is unsure the action is shown as pending review and logged."], "layers.py, api.py"],
  [
    "Thinking and tool steps in chat",
    [
      "The chat lists each tool called or blocked while the agent is still working.",
      "It shows actions, not the model's private reasoning.",
    ],
    "steps.tsx",
  ],
  [
    "Long chats",
    ["Older turns are folded into short notes that the judge never reads.", "Messages are limited to 500 words."],
    "agent.py",
  ],
  [
    "Indian banking",
    ["Rupees, UPI, fixed deposits, loans, bills, cards, cheque books, nominee, rewards, statements."],
    "india.py, services.py",
  ],
  ["Tamper-evident audit log", ["Each row carries a hash of the one before it."], "audit.py"],
  [
    "Tracing",
    ["Chat turns can be traced to LangSmith, with emails, phones and card numbers masked first."],
    "tracing.py",
  ],
  [
    "Hardening from the last review",
    [
      "The login can open only its own account, and expires on the server.",
      "Stored names and merchant text are scanned too; payee names are cut short before the judge sees them.",
    ],
    "api.py, layers.py, agent.py",
  ],
  [
    "Testing",
    ["Standard, hard and unseen attack sets, other models, and a release gate on committed results."],
    "evals/, gate.py",
  ],
];

const INVENTORY = [
  ["gpt-4o-mini", "Chooses tools and writes replies", "Chat text and the signed-in customer's tool results"],
  ["gpt-4.1-mini", "Intent judge for changes", "What the customer typed, the proposed action, saved payee names"],
];

const STATUS: Record<Status, string> = {
  "In place": "border-good/50 text-good",
  Partly: "border-warn/50 text-warn",
  "Needs an organisation": "border-bad/50 text-bad",
  "Not relevant": "text-muted-foreground",
};

function Items({ rows }: { rows: Item[] }) {
  return (
    <Accordion type="multiple">
      {rows.map(([id, name, status, how, limit, files]) => (
        <AccordionItem key={id} value={id}>
          <AccordionTrigger>
            <span className="flex flex-1 flex-wrap items-center gap-2">
              <code className="w-12 font-mono text-xs text-muted-foreground">{id}</code>
              <span className="mr-auto">{name}</span>
              <Badge variant="outline" className={STATUS[status]}>
                {status}
              </Badge>
            </span>
          </AccordionTrigger>
          <AccordionContent>
            <p className="font-medium">How it is implemented</p>
            <ul className="mt-1 list-disc pl-5">
              {how.map((h) => (
                <li key={h}>{h}</li>
              ))}
            </ul>
            <p className="mt-2 text-warn">What it does not cover: {limit}</p>
            <p className="mt-1 font-mono text-xs text-muted-foreground">{files}</p>
          </AccordionContent>
        </AccordionItem>
      ))}
    </Accordion>
  );
}

export default function Security() {
  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">How it is protected</h1>
        <p className="mt-1 max-w-2xl text-sm text-muted-foreground">
          A self-assessment of a mock bank against the OWASP Top 10 for LLM Applications 2026 and the RBI FREE-AI report
          (August 2025, recommendations rather than binding rules). It is not an audit or a certificate. “In place”
          means a control exists and is tested, not that it cannot be beaten.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Everything built, and how</CardTitle>
        </CardHeader>
        <CardContent>
          <Accordion type="multiple">
            {BUILT.map(([name, how, where]) => (
              <AccordionItem key={name} value={name}>
                <AccordionTrigger>{name}</AccordionTrigger>
                <AccordionContent>
                  <ul className="list-disc pl-5">
                    {how.map((h) => (
                      <li key={h}>{h}</li>
                    ))}
                  </ul>
                  <p className="mt-1 font-mono text-xs text-muted-foreground">{where}</p>
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>How each protection works</CardTitle>
        </CardHeader>
        <CardContent>
          <Accordion type="multiple" defaultValue={[DIAGRAMS[0].title]}>
            {DIAGRAMS.map((d) => (
              <AccordionItem key={d.title} value={d.title}>
                <AccordionTrigger>
                  <span className="flex items-center gap-2">
                    {d.title} <Badge variant="outline">{d.risk}</Badge>
                  </span>
                </AccordionTrigger>
                <AccordionContent>
                  <ol className="flex flex-col gap-2 md:flex-row md:items-stretch">
                    {d.steps.map(([label, detail, tone = "plain"], n) => (
                      <li key={label} className="flex flex-1 flex-col items-center gap-2 md:flex-row">
                        <div
                          className={cn("w-full flex-1 self-stretch rounded-xl border p-3 text-center", TONES[tone])}
                        >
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
                </AccordionContent>
              </AccordionItem>
            ))}
          </Accordion>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>OWASP Top 10 for LLM Applications 2026</CardTitle>
        </CardHeader>
        <CardContent>
          <Items rows={OWASP} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>RBI FREE-AI: recommendations for a regulated entity</CardTitle>
        </CardHeader>
        <CardContent>
          <Items rows={RBI} />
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
