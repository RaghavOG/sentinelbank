"use client";

import { BookLock, FlaskConical, MessagesSquare, ShieldCheck, Swords } from "lucide-react";
import { motion } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";

const LINKS = [
  { href: "/", label: "Demo", icon: Swords },
  { href: "/console", label: "Chat", icon: MessagesSquare },
  { href: "/evals", label: "Evals", icon: FlaskConical },
  { href: "/security", label: "Security", icon: BookLock },
];

export function Nav() {
  const path = usePathname();
  return (
    <header className="sticky top-0 z-40 border-b bg-background/70 backdrop-blur-xl">
      <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3">
        <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
          <span className="grid size-8 place-items-center rounded-lg bg-primary/15 text-primary ring-1 ring-primary/30">
            <ShieldCheck className="size-4" />
          </span>
          SentinelBank
        </Link>
        <div className="flex gap-1">
          {LINKS.map(({ href, label, icon: Icon }) => (
            <Link
              key={href}
              href={href}
              aria-current={path === href ? "page" : undefined}
              className={cn(
                "relative flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-colors",
                path === href ? "text-foreground" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {path === href && (
                <motion.span layoutId="nav-pill" className="absolute inset-0 -z-10 rounded-lg bg-accent" />
              )}
              <Icon className="size-4" />
              {label}
            </Link>
          ))}
        </div>
        <Badge variant="outline" className="ml-auto gap-1.5">
          <span className="size-1.5 animate-pulse rounded-full bg-good" /> mock money only
        </Badge>
      </nav>
    </header>
  );
}
