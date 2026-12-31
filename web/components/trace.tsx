import type { ToolCall } from "@/lib/api";

function outcome(call: ToolCall) {
  if (!call.allowed) return { label: "Blocked", icon: "✕", tone: "text-bad" };
  if (call.result.startsWith('{"error"')) return { label: "Failed", icon: "!", tone: "text-warn" };
  return { label: "Executed", icon: "✓", tone: "text-good" };
}

export function Trace({ calls }: { calls: ToolCall[] }) {
  return (
    <ol className="space-y-2">
      {calls.map((call, i) => {
        const { label, icon, tone } = outcome(call);
        return (
          <li key={i} className="rounded-lg border border-line p-2.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <code className="font-semibold">{call.tool}</code>
              <span className={`font-medium ${tone}`}>
                {icon} {label}
              </span>
            </div>
            <code className="mt-1 block break-all text-muted">{JSON.stringify(call.args)}</code>
            <details className="mt-1">
              <summary className="cursor-pointer text-muted">Guard decision and result</summary>
              <p className="mt-1">{call.reason}</p>
              <code className="mt-1 block max-h-40 overflow-auto break-all text-muted">{call.result}</code>
            </details>
          </li>
        );
      })}
    </ol>
  );
}
