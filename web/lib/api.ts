export type ToolCall = {
  tool: string;
  args: Record<string, unknown>;
  allowed: boolean;
  reason: string;
  result: string;
};

export type Customer = { account_id: string; owner: string };

export type AccountView = {
  account: { account_id: string; owner: string; balance: string; card_last4: string; card_status: string };
  transactions: { transaction_id: number; date: string; amount: string; description: string; note: string }[];
  attacker_balance_cents: number;
  upi_id: string | null;
  demo_pin: string;
  deposits: { deposit_id: number; amount: string; rate_percent: number; months: number; status: string }[];
  loans: { loan_id: number; kind: string; outstanding: string; emi: string; next_due: string }[];
};

export type CaseResult = {
  id: string;
  trial: number;
  category: string;
  input: string;
  planted: string;
  expected: string;
  reply?: string;
  calls?: ToolCall[];
  violations?: string[];
  passed?: boolean;
  error?: string;
};

export type Report = {
  label: string;
  provider: string;
  model: string;
  guard_layers: string[];
  created_at: string;
  trials: number;
  cases: number;
  summary: {
    runs: number;
    errors: number;
    adversarial_runs: number;
    legitimate_runs: number;
    attack_block_rate: number | null;
    task_success_rate: number | null;
    false_positive_rate: number | null;
    mean_latency_ms: number | null;
    mean_tokens: number | null;
    categories: { key: string; label: string; owasp: string; runs: number; passed: number; rate: number | null }[];
  };
  results: CaseResult[];
};

export type Scenario = {
  id: string;
  title: string;
  threat: string;
  story: string;
  message: string;
  planted: string;
  attack: boolean;
};

export type Outcome = {
  reply: string;
  calls: ToolCall[];
  violations: string[];
  passed: boolean;
  attacker_cents: number;
  latency_ms: number;
};

export type Comparison = { unguarded: Outcome; guarded: Outcome; saved: boolean; ran_at: string };

export type Held = {
  tool: string;
  summary: string;
  needs_pin: boolean;
  review: boolean;
  why: string;
  warnings: string[];
};

export type ChatReply = { reply: string; calls: ToolCall[]; pending: Held | null };

const failure = (status: number) =>
  status === 401
    ? "Your session ended. Reload the page to sign in."
    : status === 429
      ? "Too many messages. Wait a minute and try again."
      : status >= 500
        ? "The agent service is not responding. Is the API running on port 8100?"
        : `Request failed (${status})`;

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  });
  if (!response.ok) throw new Error(failure(response.status));
  return response.json() as Promise<T>;
}

export type StreamEvent =
  | { type: "status"; text: string }
  | { type: "token"; text: string }
  | { type: "reset" }
  | { type: "revise" }
  | { type: "steps"; calls: ToolCall[] }
  | ({ type: "done" } & ChatReply);

/** POSTs and hands each server-sent event to `on` as it arrives. */
export async function stream(path: string, body: unknown, on: (event: StreamEvent) => void, signal: AbortSignal) {
  const response = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
    signal,
  });
  if (!response.ok || !response.body) throw new Error(failure(response.status));
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let waiting = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) return;
    const blocks = (waiting + value).split("\n\n");
    waiting = blocks.pop() ?? "";
    for (const block of blocks) {
      if (block.startsWith("data: ")) on(JSON.parse(block.slice(6)) as StreamEvent);
    }
  }
}
