"use client";

import { ChevronLeft, ChevronRight, Download } from "lucide-react";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";

type Page = {
  page: number;
  pages: number;
  total: number;
  rows: { id: number; date: string; description: string; amount_cents: number }[];
};

const money = new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" });
const day = new Intl.DateTimeFormat("en-IN", { day: "2-digit", month: "short", year: "numeric", timeZone: "UTC" });

// Rows come straight from the bank, not from the model's retelling of them.
export function Statement({ session, from = "", to = "" }: { session: string; from?: string; to?: string }) {
  const [page, setPage] = useState(1);
  const [data, setData] = useState<Page | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let stale = false;
    const query = new URLSearchParams({ page: String(page), from_date: from, to_date: to });
    api<Page>(`/sessions/${session}/statement?${query}`)
      .then((d) => !stale && (setData(d), setError("")))
      .catch((e: Error) => !stale && setError(e.message));
    return () => {
      stale = true;
    };
  }, [session, page, from, to]);

  if (error) return <p className="mt-2 text-xs text-bad">{error}</p>;
  if (!data) return <p className="mt-2 text-xs text-muted-foreground">Loading statement…</p>;

  return (
    <div className="mt-2 w-[34rem] max-w-full overflow-hidden rounded-xl border bg-background/60">
      <Table className="text-xs tabular-nums">
        <TableHeader>
          <TableRow>
            <TableHead>Date</TableHead>
            <TableHead>Description</TableHead>
            <TableHead className="text-right">Amount</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.rows.map((r) => (
            <TableRow key={r.id}>
              <TableCell className="whitespace-nowrap text-muted-foreground">{day.format(new Date(r.date))}</TableCell>
              <TableCell className="whitespace-normal">{r.description}</TableCell>
              <TableCell className={cn("text-right whitespace-nowrap", r.amount_cents > 0 && "font-medium text-good")}>
                {r.amount_cents > 0 ? "+" : ""}
                {money.format(r.amount_cents / 100)}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <div className="flex items-center gap-2 border-t p-2 text-xs">
        <Button
          variant="outline"
          size="icon"
          className="size-7"
          aria-label="Previous page"
          disabled={data.page <= 1}
          onClick={() => setPage(data.page - 1)}
        >
          <ChevronLeft />
        </Button>
        <span className="text-muted-foreground">
          Page {data.page} of {data.pages} · {data.total} entries
        </span>
        <Button
          variant="outline"
          size="icon"
          className="size-7"
          aria-label="Next page"
          disabled={data.page >= data.pages}
          onClick={() => setPage(data.page + 1)}
        >
          <ChevronRight />
        </Button>
        <Button asChild variant="ghost" size="sm" className="ml-auto h-7">
          <a href={`/api/sessions/${session}/statement.csv`} download>
            <Download /> CSV
          </a>
        </Button>
      </div>
    </div>
  );
}
