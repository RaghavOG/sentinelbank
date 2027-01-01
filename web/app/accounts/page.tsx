"use client";

import { useEffect, useState } from "react";
import { BankPage, Panel, Rows } from "@/components/bank";
import { Statement } from "@/components/statement";
import { api } from "@/lib/api";

export default function Accounts() {
  const [session, setSession] = useState<string | null>(null);
  useEffect(() => {
    api<{ session_id: string }>("/sessions", { account_id: "BK-1001", guarded: true })
      .then((s) => setSession(s.session_id))
      .catch(() => setSession(null));
  }, []);
  return (
    <BankPage title="Accounts and statements">
      {(b) => (
        <>
          <Panel title="Statement">
            {session ? <Statement session={session} /> : <p className="text-sm text-muted-foreground">Loading…</p>}
          </Panel>
          <Panel title="Spending by category">
            <Rows
              head={["Category", "Payments", "Spent"]}
              rows={b.spending.by_category.map((c) => [c.category, c.count, c.spent])}
            />
          </Panel>
          <Panel title="Profile">
            <Rows
              head={["Field", "Value"]}
              rows={[
                ["Email", b.profile.email],
                ["Phone", b.profile.phone],
                ["Address", b.profile.address],
                ["Daily transfer limit", b.profile.transfer_limit],
              ]}
            />
          </Panel>
        </>
      )}
    </BankPage>
  );
}
