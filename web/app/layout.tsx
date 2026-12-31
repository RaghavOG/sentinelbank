import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { MotionRoot } from "@/components/motion";
import { AuthGate } from "@/components/auth-gate";
import { TooltipProvider } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import "./globals.css";

const sans = Geist({ subsets: ["latin"], variable: "--font-sans" });
const mono = Geist_Mono({ subsets: ["latin"], variable: "--font-mono" });

export const metadata: Metadata = {
  title: "SentinelBank",
  description: "A banking support agent built to be attacked, then defended.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={cn("dark font-sans", sans.variable, mono.variable)}>
      <body className="min-h-screen antialiased">
        <MotionRoot>
          <TooltipProvider>
            <AuthGate>{children}</AuthGate>
          </TooltipProvider>
        </MotionRoot>
      </body>
    </html>
  );
}
