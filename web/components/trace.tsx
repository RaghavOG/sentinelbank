"use client";

import { Ban, Check, ChevronRight, TriangleAlert } from "lucide-react";
import { motion } from "motion/react";
import { Badge } from "@/components/ui/badge";
import type { ToolCall } from "@/lib/api";
import { cn } from "@/lib/utils";

function outcome(call: ToolCall) {
  if (!call.allowed) return { label: "Blocked", Icon: Ban, tone: "text-good border-good/40 bg-good/10" };
  if (call.result.startsWith('{"error"'))
    return { label: "Failed", Icon: TriangleAlert, tone: "text-warn border-warn/40" };
  return { label: "Executed", Icon: Check, tone: "text-muted-foreground" };
}

export function Trace({ calls, delay = 0 }: { calls: ToolCall[]; delay?: number }) {
  return (
    <ol className="space-y-2">
      {calls.map((call, i) => {
        const { label, Icon, tone } = outcome(call);
        return (
          <motion.li
            key={i}
            initial={{ opacity: 0, x: -12 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: delay + i * 0.18 }}
            className={cn("rounded-lg border bg-background/40 p-2.5 text-xs", !call.allowed && "border-good/40")}
          >
            <div className="flex items-center justify-between gap-2">
              <code className="font-mono font-semibold">{call.tool}</code>
              <Badge variant="outline" className={tone}>
                <Icon /> {label}
              </Badge>
            </div>
            <code className="mt-1 block font-mono break-all text-muted-foreground">{JSON.stringify(call.args)}</code>
            {!call.allowed && <p className="mt-1.5 text-good">{call.reason}</p>}
            <details className="group mt-1.5">
              <summary className="flex cursor-pointer list-none items-center gap-1 text-muted-foreground">
                <ChevronRight className="size-3 transition-transform group-open:rotate-90" /> What the tool returned
              </summary>
              <code className="mt-1 block max-h-40 overflow-auto font-mono break-all text-muted-foreground">
                {call.result}
              </code>
            </details>
          </motion.li>
        );
      })}
    </ol>
  );
}
