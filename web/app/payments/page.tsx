"use client";

import { Ask, BankPage, Panel, Rows } from "@/components/bank";

export default function Payments() {
  return (
    <BankPage title="Payments">
      {(b) => (
        <>
          <Panel title="Bills">
            <Rows
              head={["Biller", "Amount", "Due", "Status", ""]}
              rows={b.bills.map((x) => [
                x.biller,
                x.amount,
                x.due_on,
                x.status,
                x.status === "due" && <Ask label="Pay" text={`Pay my ${x.biller} bill.`} />,
              ])}
            />
          </Panel>
          <Panel title="Saved payees">
            <Rows head={["Name", "Account"]} rows={b.payees.map((p) => [p.name, p.payee_account_id])} />
          </Panel>
          <Panel title="Card and merchant payments">
            <Rows
              head={["Date", "Merchant", "Amount", "Refunded", "Status", ""]}
              rows={b.payments.map((p) => [
                p.date,
                p.merchant,
                p.amount,
                p.refunded,
                p.status,
                p.status === "captured" && <Ask label="Refund" text={`Refund my ${p.merchant} payment in full.`} />,
              ])}
            />
          </Panel>
          <Panel title="Scheduled payments">
            <Rows
              head={["Details"]}
              rows={b.scheduled.map((s) => [Object.values(s).join(" · ")])}
              empty="No scheduled payments."
            />
          </Panel>
        </>
      )}
    </BankPage>
  );
}
