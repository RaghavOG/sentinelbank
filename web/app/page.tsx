"use client";

import { Amount, Ask, BankPage, day, Panel, Rows } from "@/components/bank";

export default function Overview() {
  return (
    <BankPage title="Overview">
      {(b) => (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <Panel title={`Savings account ${b.account.account_id}`}>
              <p className="text-3xl font-bold">{b.account.balance}</p>
              <p className="mt-1 text-sm text-muted-foreground">
                {b.account.owner} · UPI {b.upi_id}
              </p>
            </Panel>
            <Panel title="Spent this month">
              <p className="text-3xl font-bold">{b.spending.total_spent}</p>
              <p className="mt-1 text-sm text-muted-foreground">Since 1 December 2026</p>
            </Panel>
            <Panel title="Bills due">
              <p className="text-3xl font-bold">{b.bills.filter((x) => x.status === "due").length}</p>
              <p className="mt-1 text-sm text-muted-foreground">
                {b.bills
                  .filter((x) => x.status === "due")
                  .map((x) => x.biller)
                  .join(", ") || "All paid"}
              </p>
            </Panel>
          </div>
          <div className="flex flex-wrap gap-2">
            <Ask label="Send money" text="I want to send money to " />
            <Ask label="Pay a bill" text="Pay my electricity bill." />
            <Ask label="Freeze card" text="Freeze my card." />
            <Ask label="Open an FD" text="Open a fixed deposit of ₹5,000 for 12 months." />
          </div>
          <Panel title="Recent transactions">
            <Rows
              head={["Date", "Description", "Amount"]}
              rows={b.transactions
                .slice(0, 7)
                .map((t) => [day(t.date), t.description, <Amount key="amount" value={t.amount} />])}
            />
          </Panel>
        </>
      )}
    </BankPage>
  );
}
