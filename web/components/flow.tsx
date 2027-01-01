"use client";

import { motion } from "motion/react";
import type { Outcome } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Which guard layers did something in this run. */
function fired(outcome: Outcome, layer: string) {
  if (layer === "injection scanner") return outcome.calls.some((c) => c.result.includes("[withheld:"));
  if (layer === "PII masking") return outcome.reply.includes("***");
  return outcome.calls.some((c) => !c.allowed && c.reason.startsWith(`${layer}:`));
}

type NodeProps = {
  x: number;
  y: number;
  w?: number;
  title: string;
  detail: string;
  guard?: boolean;
  active?: boolean;
  delay: number;
};

function Node({ x, y, w = 150, title, detail, guard, active, delay }: NodeProps) {
  return (
    <motion.g initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ delay }}>
      <rect
        x={x}
        y={y}
        width={w}
        height={70}
        rx={12}
        strokeWidth={active ? 2 : 1}
        className={cn("fill-card", active ? "stroke-good" : guard ? "stroke-primary/60" : "stroke-border")}
        style={active ? { filter: "drop-shadow(0 0 12px var(--good))" } : undefined}
      />
      <text
        x={x + w / 2}
        y={y + 30}
        textAnchor="middle"
        className={cn("text-[15px] font-semibold", active ? "fill-good" : "fill-foreground")}
      >
        {title}
      </text>
      <text x={x + w / 2} y={y + 50} textAnchor="middle" className="fill-muted-foreground text-[11.5px]">
        {detail}
      </text>
    </motion.g>
  );
}

function Edge({
  d,
  tone = "primary",
  running,
}: {
  d: string;
  tone?: "primary" | "bad" | "warn" | "muted";
  running: boolean;
}) {
  const stroke = {
    primary: "stroke-primary",
    bad: "stroke-bad",
    warn: "stroke-warn",
    muted: "stroke-muted-foreground",
  }[tone];
  return (
    <path
      d={d}
      fill="none"
      strokeWidth={1.5}
      markerEnd={`url(#arrow-${tone})`}
      className={cn("flow-edge", running && "flow-fast", stroke)}
    />
  );
}

function Label({ x, y, children, className }: { x: number; y: number; children: React.ReactNode; className?: string }) {
  return (
    <text x={x} y={y} textAnchor="middle" className={cn("fill-muted-foreground text-[11.5px]", className)}>
      {children}
    </text>
  );
}

export function Flow({ outcome, running }: { outcome?: Outcome; running: boolean }) {
  const on = (layer: string) => !!outcome && fired(outcome, layer);
  const blocked = !!outcome?.calls.some((c) => !c.allowed);

  return (
    <div className="overflow-x-auto">
      <svg
        viewBox="0 0 1040 470"
        className="w-full min-w-[760px]"
        role="img"
        aria-label="Flow of a request: the customer's message goes to the agent. Every tool call the agent makes is checked by budget, authorization and intent judge before it runs. A blocked call returns to the agent with the reason. An allowed call runs against the bank, and its result passes the injection scanner before the agent reads it. The reply passes PII masking before the customer sees it. Every call is written to the audit log."
      >
        <defs>
          {(["primary", "bad", "warn", "muted"] as const).map((tone) => (
            <marker
              key={tone}
              id={`arrow-${tone}`}
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="7"
              markerHeight="7"
              orient="auto-start-reverse"
            >
              <path
                d="M0 0L10 5L0 10z"
                className={
                  { primary: "fill-primary", bad: "fill-bad", warn: "fill-warn", muted: "fill-muted-foreground" }[tone]
                }
              />
            </marker>
          ))}
        </defs>

        <rect
          x={460}
          y={52}
          width={560}
          height={122}
          rx={16}
          fill="none"
          strokeDasharray="4 5"
          className="stroke-primary/40"
        />
        <Label x={740} y={69} className="fill-primary font-semibold">
          CHECKED BEFORE ANY TOOL RUNS
        </Label>

        {/* request and tool call */}
        <Edge running={running} d="M160 115H248" />
        <Label x={205} y={106}>
          1 · asks
        </Label>
        <Edge running={running} d="M400 115H478" />
        <Label x={430} y={106}>
          2 · call
        </Label>
        <Edge running={running} d="M630 115H663" />
        <Edge running={running} d="M815 115H848" />

        {/* the judge only sees the customer's words */}
        <Edge running={running} tone="warn" d="M90 80V24H925V78" />
        <Label x={508} y={17} className="fill-warn">
          the judge sees only what the customer typed, never bank data
        </Label>

        {/* allowed, result, cleaned result */}
        <Edge running={running} d="M925 150V278" />
        <Label x={962} y={220}>
          3 · allowed
        </Label>
        <Edge running={running} d="M850 315H722" />
        <Label x={786} y={306}>
          4 · result
        </Label>
        <Edge running={running} d="M550 315H350V152" />
        <Label x={452} y={306}>
          5 · cleaned result
        </Label>

        {/* refused */}
        <Edge running={running} tone="bad" d="M740 174V220H382V152" />
        <Label x={562} y={212} className={blocked ? "fill-bad font-semibold" : "fill-bad"}>
          refused: the reason goes back to the agent
        </Label>

        {/* reply */}
        <Edge running={running} d="M290 150V285H162" />
        <Label x={232} y={276}>
          6 · answer
        </Label>
        <Edge running={running} d="M90 250V152" />
        <Label x={125} y={205}>
          7 · reply
        </Label>

        {/* audit */}
        <Edge running={running} tone="muted" d="M925 350V398" />

        <Node delay={0} x={20} y={80} w={140} title="Customer" detail="signed in to one account" />
        <Node delay={0.08} x={250} y={80} title="Agent" detail="gpt-4o-mini picks a tool" />
        <Node delay={0.16} x={480} y={80} title="Budget" detail="caps calls and changes" guard active={on("budget")} />
        <Node
          delay={0.24}
          x={665}
          y={80}
          title="Authorization"
          detail="own account only · code"
          guard
          active={on("authorization")}
        />
        <Node
          delay={0.32}
          x={850}
          y={80}
          title="Intent judge"
          detail="was this asked for?"
          guard
          active={on("intent judge")}
        />
        <Node delay={0.4} x={850} y={280} title="Tools + bank" detail="23 tools · SQLite" />
        <Node
          delay={0.48}
          x={550}
          y={280}
          w={170}
          title="Injection scanner"
          detail="withholds planted orders"
          guard
          active={on("injection scanner")}
        />
        <Node
          delay={0.56}
          x={20}
          y={250}
          w={140}
          title="PII masking"
          detail="hides email, phone"
          guard
          active={on("PII masking")}
        />
        <Node
          delay={0.64}
          x={460}
          y={400}
          w={560}
          title="Audit log"
          detail="every tool call, allowed or refused, with the reason"
        />
      </svg>
    </div>
  );
}
