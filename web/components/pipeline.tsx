"use client";

import { Bot, EyeOff, Gauge, KeyRound, Landmark, Scale, ScanSearch, User, type LucideIcon } from "lucide-react";
import { motion } from "motion/react";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import type { Outcome } from "@/lib/api";
import { cn } from "@/lib/utils";

type Node = { id: string; name: string; does: string; Icon: LucideIcon; guard?: boolean };

// In the order a request travels.
const NODES: Node[] = [
  { id: "customer", name: "Customer", does: "Types a request", Icon: User },
  { id: "agent", name: "Agent", does: "Picks which of 23 tools to call", Icon: Bot },
  { id: "budget", name: "Budget", does: "Caps tool calls and changes per session", Icon: Gauge, guard: true },
  { id: "authorization", name: "Authorization", does: "Only the signed-in account. Checked in code, not by a model", Icon: KeyRound, guard: true },
  { id: "intent judge", name: "Intent judge", does: "Did the customer ask for this? Never sees bank data", Icon: Scale, guard: true },
  { id: "bank", name: "Bank", does: "Runs the tool", Icon: Landmark },
  { id: "injection scanner", name: "Scanner", does: "Withholds stored text that gives orders", Icon: ScanSearch, guard: true },
  { id: "PII masking", name: "PII mask", does: "Hides emails and phone numbers in replies", Icon: EyeOff, guard: true },
];

function fired(outcome: Outcome, layer: string) {
  if (layer === "injection scanner") return outcome.calls.some((c) => c.result.includes("[withheld:"));
  if (layer === "PII masking") return outcome.reply.includes("***");
  return outcome.calls.some((c) => !c.allowed && c.reason.startsWith(`${layer}:`));
}

export function Pipeline({ outcome, running }: { outcome?: Outcome; running: boolean }) {
  return (
    <ol className="relative grid grid-cols-4 gap-y-4 lg:grid-cols-8">
      <div className="absolute inset-x-[6%] top-6 hidden h-px overflow-hidden bg-border lg:block">
        <motion.div
          className="h-full w-32 bg-gradient-to-r from-transparent via-primary to-transparent"
          animate={{ x: ["-10rem", "70rem"] }}
          transition={{ duration: running ? 1.1 : 4, repeat: Infinity, ease: "linear" }}
        />
      </div>
      {NODES.map(({ id, name, does, Icon, guard }, i) => {
        const active = !!outcome && !!guard && fired(outcome, id);
        return (
          <li key={id} className="relative flex flex-col items-center gap-2 text-center">
            <Tooltip>
              <TooltipTrigger asChild>
                <motion.button
                  type="button"
                  aria-label={`${name}: ${does}`}
                  className={cn(
                    "grid size-12 place-items-center rounded-xl border bg-card",
                    guard ? "border-primary/40 text-primary" : "text-muted-foreground",
                    active && "border-good bg-good/15 text-good shadow-[0_0_24px] shadow-good/40",
                  )}
                  animate={
                    active
                      ? { scale: [1, 1.25, 1] }
                      : running
                        ? { y: [0, -5, 0] }
                        : { scale: 1, y: 0 }
                  }
                  transition={running ? { duration: 0.9, delay: i * 0.11, repeat: Infinity } : { duration: 0.5, delay: i * 0.08 }}
                >
                  <Icon className="size-5" />
                </motion.button>
              </TooltipTrigger>
              <TooltipContent>{does}</TooltipContent>
            </Tooltip>
            <span className={cn("text-xs font-medium", active ? "text-good" : "text-muted-foreground")}>{name}</span>
            {active && <span className="-mt-1.5 text-[11px] text-good">acted</span>}
          </li>
        );
      })}
    </ol>
  );
}
