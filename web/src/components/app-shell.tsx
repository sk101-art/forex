"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Moon, Search, Sun, Activity } from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useUIStore } from "@/lib/store";
import { fetchForecastLatest } from "@/lib/api";
import { DataStatusBadge, Button } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import type { HorizonMin } from "@/lib/types";

const NAV = [
  { href: "/", label: "Market now" },
  { href: "/pair/EURUSD", label: "Pair view" },
  { href: "/track-record", label: "Track record" },
  { href: "/best-time", label: "Best time" },
  { href: "/alerts", label: "Alerts" },
  { href: "/methodology", label: "Methodology" },
];

const PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const {
    horizon,
    setHorizon,
    theme,
    toggleTheme,
    useLocalTime,
    setUseLocalTime,
    selectedPair,
    setSelectedPair,
  } = useUIStore();

  const [searchOpen, setSearchOpen] = useState(false);
  const [query, setQuery] = useState("");

  const { data } = useQuery({
    queryKey: ["forecast-latest", horizon],
    queryFn: () => fetchForecastLatest(horizon),
  });

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((v) => !v);
      } else if (e.key === "Escape") {
        setSearchOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const filteredPairs = PAIRS.filter((p) =>
    p.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="min-h-screen flex flex-col bg-[var(--bg)] text-[var(--text)]">
      <header className="sticky top-0 z-40 border-b border-[var(--border)] bg-[var(--panel)]/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-2.5">
          <div className="flex items-center gap-4">
            <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
              <Activity className="h-4 w-4 text-[var(--accent)]" />
              <span>FX Move Forecast</span>
            </Link>
            <nav aria-label="Primary" className="hidden md:flex items-center gap-1">
              {NAV.map((item) => {
                const href =
                  item.href.startsWith("/pair")
                    ? `/pair/${selectedPair}`
                    : item.href;
                const active =
                  item.href === "/"
                    ? pathname === "/"
                    : pathname.startsWith(item.href === "/pair/EURUSD" ? "/pair" : item.href);
                return (
                  <Link
                    key={item.href}
                    href={href}
                    className={cn(
                      "rounded-[8px] px-2.5 py-1 text-sm transition-colors",
                      active
                        ? "bg-[var(--panel-raised)] text-[var(--text)] font-medium"
                        : "text-[var(--text-muted)] hover:text-[var(--text)]"
                    )}
                  >
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setSearchOpen(true)}
              aria-label="Search pairs (Ctrl+K)"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden sm:inline text-[var(--text-muted)]">Pairs</span>
              <kbd className="hidden sm:inline rounded border border-[var(--border)] px-1 text-[10px] text-[var(--text-muted)]">
                ⌘K
              </kbd>
            </Button>

            <div
              role="group"
              aria-label="Forecast horizon"
              className="inline-flex rounded-[8px] border border-[var(--border)] bg-[var(--panel-raised)] p-0.5"
            >
              {([5, 15, 60] as HorizonMin[]).map((h) => (
                <button
                  key={h}
                  onClick={() => setHorizon(h)}
                  className={cn(
                    "rounded-[6px] px-2 py-0.5 text-xs font-medium tabular-nums cursor-pointer",
                    horizon === h
                      ? "bg-[var(--accent)] text-white"
                      : "text-[var(--text-muted)] hover:text-[var(--text)]"
                  )}
                >
                  {h}m
                </button>
              ))}
            </div>

            <Button
              variant="secondary"
              size="sm"
              onClick={() => setUseLocalTime(!useLocalTime)}
              aria-label="Toggle UTC or local time"
            >
              {useLocalTime ? "Local" : "UTC"}
            </Button>

            <Button
              variant="secondary"
              size="sm"
              onClick={toggleTheme}
              aria-label="Toggle color theme"
            >
              {theme === "dark" ? (
                <Sun className="h-3.5 w-3.5" />
              ) : (
                <Moon className="h-3.5 w-3.5" />
              )}
            </Button>

            <DataStatusBadge
              status={data?.data_status ?? "replay"}
              generatedAt={data?.generated_at}
            />
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6">
        {children}
      </main>

      <footer className="border-t border-[var(--border)] bg-[var(--panel)] py-4">
        <div className="mx-auto flex max-w-7xl flex-col gap-1 px-4 text-xs text-[var(--text-muted)] sm:flex-row sm:items-center sm:justify-between">
          <p>
            Information only, not financial advice. Forecasts the size of price
            moves, not their direction. Past hit rates do not guarantee future
            results. Trading currencies carries risk of loss.
          </p>
          <Link href="/kitchen-sink" className="underline hover:text-[var(--text)]">
            Design tokens
          </Link>
        </div>
      </footer>

      {searchOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Jump to currency pair"
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 pt-24 px-4"
          onClick={() => setSearchOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-[10px] border border-[var(--border)] bg-[var(--panel)] p-3 shadow-xl"
            onClick={(e) => e.stopPropagation()}
          >
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Jump to pair (e.g. EURUSD)..."
              className="w-full rounded-[8px] border border-[var(--border)] bg-[var(--panel-raised)] px-3 py-2 text-sm text-[var(--text)]"
            />
            <div className="mt-2 flex flex-col gap-1">
              {filteredPairs.map((p) => (
                <button
                  key={p}
                  onClick={() => {
                    setSelectedPair(p);
                    setSearchOpen(false);
                    setQuery("");
                    router.push(`/pair/${p}`);
                  }}
                  className="flex items-center justify-between rounded-[8px] px-3 py-2 text-left text-sm hover:bg-[var(--panel-raised)] cursor-pointer"
                >
                  <span className="font-mono font-medium">{p}</span>
                  <span className="text-xs text-[var(--text-muted)]">Open pair view</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
