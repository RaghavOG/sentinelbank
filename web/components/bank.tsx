"use client";

import { Bot } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

export type Banking = {
  account: { account_id: string; owner: string; balance: string; card_last4: string; card_status: string };
  upi_id: string | null;
  transactions: { transaction_id: number; date: string; amount: string; description: string }[];
  spending: { total_spent: string; by_category: { category: string; count: number; spent: string }[] };
  payees: { beneficiary_id: number; name: string; payee_account_id: string }[];
  scheduled: Record<string, string | number>[];
  deposits: {
    deposit_id: number;
    amount: string;
    rate_percent: number;
    months: number;
    opened_on: string;
    status: string;
  }[];
  loans: { loan_id: number; kind: string; outstanding: string; rate_percent: number; emi: string; next_due: string }[];
  bills: { bill_id: number; biller: string; amount: string; due_on: string; status: string }[];
  card: { atm_daily_limit: string; online_daily_limit: string; international_use: boolean };
  payments: { payment_id: string; merchant: string; date: string; amount: string; refunded: string; status: string }[];
  requests: { request_id: number; request: string; details: string; raised_on: string; status: string }[];
  nominee: { name: string | null; relationship?: string };
  rewards: { points: number; worth: string };
  profile: { email: string; phone: string; address: string; date_of_birth: string; transfer_limit: string };
};

/** Every bank page reads the same overview. Changes are made through the assistant, behind the guards. */
export function BankPage({ title, children }: { title: string; children: (bank: Banking) => React.ReactNode }) {
  const [bank, setBank] = useState<Banking | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<Banking>("/banking")
      .then(setBank)
      .catch((e: Error) => setError(e.message));
  }, []);
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold">{title}</h1>
      {error && (
        <p role="alert" className="text-bad">
          {error}
        </p>
      )}
      {!bank && !error && <Skeleton className="h-64" />}
      {bank && children(bank)}
    </div>
  );
}

export function Panel({
  title,
  children,
  className,
}: {
  title: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <Card className={cn("min-w-0", className)}>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}

export function Rows({
  head,
  rows,
  empty = "Nothing here yet.",
}: {
  head: string[];
  rows: React.ReactNode[][];
  empty?: string;
}) {
  if (!rows.length) return <p className="text-sm text-muted-foreground">{empty}</p>;
  return (
    <Table className="tabular-nums">
      <TableHeader>
        <TableRow>
          {head.map((h) => (
            <TableHead key={h}>{h}</TableHead>
          ))}
        </TableRow>
      </TableHeader>
      <TableBody>
        {rows.map((row, i) => (
          <TableRow key={i}>
            {row.map((cell, j) => (
              <TableCell key={j}>{cell}</TableCell>
            ))}
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}

/** "2026-12-22" as "22 Dec 2026". */
export const day = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });

/** Money in is green and signed; money out stays plain. */
export function Amount({ value }: { value: string }) {
  return value.startsWith("-") ? <span>{value}</span> : <span className="font-medium text-good">+{value}</span>;
}

export function Ask({ text, label }: { text: string; label: string }) {
  return (
    <Link
      href={{ pathname: "/assistant", query: { ask: text } }}
      className="inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-sm font-medium hover:bg-accent"
    >
      <Bot className="size-4 text-primary" /> {label}
    </Link>
  );
}
