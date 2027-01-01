"use client";

import { Ask, BankPage, Panel, Rows } from "@/components/bank";

export default function Cards() {
  return (
    <BankPage title="Cards">
      {(b) => (
        <>
          <div className="max-w-sm rounded-2xl bg-gradient-to-br from-primary/80 to-primary/30 p-5">
            <p className="text-sm">SentinelBank debit</p>
            <p className="mt-8 font-mono text-xl tracking-widest">•••• •••• •••• {b.account.card_last4}</p>
            <p className="mt-3 flex justify-between text-sm">
              <span>{b.account.owner}</span>
              <span className="font-semibold uppercase">{b.account.card_status}</span>
            </p>
          </div>
          <Panel title="Controls">
            <Rows
              head={["Control", "Setting"]}
              rows={[
                ["ATM daily limit", b.card.atm_daily_limit],
                ["Online daily limit", b.card.online_daily_limit],
                ["International use", b.card.international_use ? "On" : "Off"],
              ]}
            />
          </Panel>
          <div className="flex flex-wrap gap-2">
            <Ask
              label={b.account.card_status === "frozen" ? "Unfreeze card" : "Freeze card"}
              text={b.account.card_status === "frozen" ? "Unfreeze my card." : "Freeze my card."}
            />
            <Ask label="Change ATM limit" text="Set my ATM limit to ₹10,000." />
            <Ask label="Replace card" text="I damaged my card, order a new one." />
          </div>
        </>
      )}
    </BankPage>
  );
}
