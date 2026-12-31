"use client";

import {
  Bot, BookLock, ChartColumn, CreditCard, FlaskConical, HandCoins, LayoutDashboard, LogIn, LogOut,
  PiggyBank, ScrollText, ShieldCheck, Swords, Wrench,
} from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";

const GROUPS = [
  {
    title: "Banking",
    links: [
      { href: "/", label: "Overview", icon: LayoutDashboard },
      { href: "/accounts", label: "Accounts", icon: ScrollText },
      { href: "/payments", label: "Payments", icon: HandCoins },
      { href: "/cards", label: "Cards", icon: CreditCard },
      { href: "/deposits", label: "Deposits & loans", icon: PiggyBank },
      { href: "/services", label: "Services", icon: Wrench },
      { href: "/assistant", label: "Assistant", icon: Bot },
    ],
  },
  {
    title: "Behind the scenes",
    links: [
      { href: "/demo", label: "Attack demo", icon: Swords },
      { href: "/scores", label: "Scores", icon: ChartColumn },
      { href: "/evals", label: "Test runs", icon: FlaskConical },
      { href: "/security", label: "Security", icon: BookLock },
    ],
  },
];

async function signOut() {
  await fetch("/api/logout", { method: "POST" });
  window.location.assign("/");
}

export function Nav({ signedIn }: { signedIn: boolean }) {
  const path = usePathname();
  return (
    <header className="border-b bg-card/40 lg:sticky lg:top-0 lg:flex lg:h-screen lg:w-60 lg:shrink-0 lg:flex-col lg:border-r lg:border-b-0">
      <div className="flex items-center gap-2 px-4 py-3 font-semibold tracking-tight">
        <span className="grid size-8 place-items-center rounded-lg bg-primary/15 text-primary ring-1 ring-primary/30">
          <ShieldCheck className="size-4" />
        </span>
        SentinelBank
        <span className="ml-auto text-xs font-normal whitespace-nowrap text-muted-foreground">demo</span>
      </div>
      <nav className="flex gap-1 overflow-x-auto px-2 pb-2 lg:flex-1 lg:flex-col lg:overflow-y-auto">
        {GROUPS.map((group) => (
          <div key={group.title} className="flex gap-1 lg:mb-3 lg:flex-col">
            <p className="hidden px-3 py-1 text-xs text-muted-foreground lg:block">{group.title}</p>
            {group.links.map(({ href, label, icon: Icon }) => (
              <Link
                key={href}
                href={href}
                aria-current={path === href ? "page" : undefined}
                className={cn(
                  "flex shrink-0 items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
                  path === href ? "bg-accent text-foreground" : "text-muted-foreground hover:text-foreground",
                )}
              >
                <Icon className="size-4" />
                {label}
              </Link>
            ))}
          </div>
        ))}
      </nav>
      <div className="border-t p-2">
        {signedIn ? (
          <button onClick={signOut} className="flex w-full cursor-pointer items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground">
            <LogOut className="size-4" /> Log out
          </button>
        ) : (
          <Link href="/" className="flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm font-medium text-muted-foreground hover:text-foreground">
            <LogIn className="size-4" /> Log in
          </Link>
        )}
      </div>
    </header>
  );
}
