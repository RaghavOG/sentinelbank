"use client";

import { Ask, BankPage, Panel, Rows } from "@/components/bank";

export default function Deposits() {
  return (
    <BankPage title="Deposits and loans">
      {(b) => (
        <>
          <Panel title="Fixed deposits">
            <Rows
              head={["Amount", "Rate", "Months", "Opened", "Status"]}
              rows={b.deposits.map((d) => [d.amount, `${d.rate_percent}%`, d.months, d.opened_on, d.status])}
            />
          </Panel>
          <Panel title="Loans">
            <Rows
              head={["Loan", "Outstanding", "Rate", "EMI", "Next due"]}
              rows={b.loans.map((l) => [l.kind, l.outstanding, `${l.rate_percent}%`, l.emi, l.next_due])}
            />
          </Panel>
          <div className="flex flex-wrap gap-2">
            <Ask label="Open an FD" text="Open a fixed deposit of ₹5,000 for 12 months." />
            <Ask label="FD rates" text="What are the fixed deposit rates?" />
            <Ask label="Pay EMI" text="Pay my loan EMI." />
            <Ask label="Interest certificate" text="Show my FD interest certificate for 2026." />
          </div>
        </>
      )}
    </BankPage>
  );
}
