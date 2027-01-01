"use client";

import { Ask, BankPage, Panel, Rows } from "@/components/bank";

export default function Services() {
  return (
    <BankPage title="Services">
      {(b) => (
        <>
          <div className="grid gap-3 sm:grid-cols-2">
            <Panel title="Nominee">
              <p className="text-lg font-semibold">{b.nominee.name ?? "Not registered"}</p>
              <p className="text-sm text-muted-foreground">{b.nominee.relationship}</p>
            </Panel>
            <Panel title="Reward points">
              <p className="text-lg font-semibold">{b.rewards.points} points</p>
              <p className="text-sm text-muted-foreground">Worth {b.rewards.worth}</p>
            </Panel>
          </div>
          <Panel title="Service requests">
            <Rows
              head={["No.", "Request", "Details", "Raised", "Status"]}
              rows={b.requests.map((r) => [r.request_id, r.request, r.details, r.raised_on, r.status])}
              empty="No requests raised."
            />
          </Panel>
          <div className="flex flex-wrap gap-2">
            <Ask label="Order cheque book" text="Order a cheque book." />
            <Ask label="Stop a cheque" text="Stop cheque number 000123." />
            <Ask label="Change nominee" text="Change my nominee to " />
            <Ask label="Find a branch" text="What is the IFSC of your Delhi branches?" />
          </div>
        </>
      )}
    </BankPage>
  );
}
