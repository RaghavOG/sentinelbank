import { Ban, Check, ShieldQuestion } from "lucide-react";
import { motion } from "motion/react";
import type { ToolCall } from "@/lib/api";

// What the agent did, from the audit log. This is its actions, not the model's private reasoning.
export function Steps({ calls, live = false }: { calls: ToolCall[]; live?: boolean }) {
  return (
    <details className="mb-2 rounded-lg border bg-background/50 text-xs" open>
      <summary className="cursor-pointer px-2.5 py-1.5 text-muted-foreground">
        {live ? "Thinking…" : `${calls.length} step${calls.length > 1 ? "s" : ""} taken`}
      </summary>
      <ol className="space-y-1 border-t px-2.5 py-1.5">
        {calls.map((c, i) => {
          const waiting = !c.allowed && c.reason.startsWith("upi pin:");
          const Icon = c.allowed ? Check : waiting ? ShieldQuestion : Ban;
          return (
            <motion.li
              key={i}
              initial={{ opacity: 0, x: -8 }}
              animate={{ opacity: 1, x: 0 }}
              className="flex items-start gap-1.5"
            >
              <Icon className={`mt-0.5 size-3 shrink-0 ${c.allowed ? "text-good" : "text-warn"}`} />
              <span className="break-words">
                {c.allowed ? "Called " : waiting ? "Waiting for PIN: " : "Blocked "}
                <code className="font-mono font-semibold">{c.tool}</code>
                {!c.allowed && !waiting && <span className="text-muted-foreground"> · {c.reason}</span>}
              </span>
            </motion.li>
          );
        })}
      </ol>
    </details>
  );
}
