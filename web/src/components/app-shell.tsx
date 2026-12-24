"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  CandlestickChart,
  Clock,
  HelpCircle,
  LayoutGrid,
  Moon,
  Search,
  Sun,
  X,
  FlaskConical,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { useUIStore } from "@/lib/store";
import { fetchForecastLatest, IS_REPLAY_MODE } from "@/lib/api";
import { DataStatusBadge, Button } from "@/components/ui/primitives";
import { cn } from "@/lib/utils";
import type { HorizonMin } from "@/lib/types";

const NAV = [
  { href: "/", label: "Market now", shortLabel: "Market", icon: LayoutGrid },
  { href: "/pair/EURUSD", label: "Pair view", shortLabel: "Pair", icon: CandlestickChart },
  { href: "/results", label: "Frozen test", shortLabel: "Result", icon: FlaskConical },
  { href: "/track-record", label: "Track record", shortLabel: "Proof", icon: BarChart3 },
  { href: "/best-time", label: "Best time", shortLabel: "Hours", icon: Clock },
  { href: "/alerts", label: "Alerts", shortLabel: "Alerts", icon: Bell },
  { href: "/methodology", label: "Methodology", shortLabel: "Method", icon: BookOpen },
];

const PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"];

function isTypingTarget(target: EventTarget | null): boolean {
  if (!(target instanceof HTMLElement)) return false;
  const tag = target.tagName;
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return true;
  if (target.isContentEditable) return true;
  return false;
}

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
    toggleCompareAtr,
    selectedPair,
    setSelectedPair,
  } = useUIStore();

  const [searchOpen, setSearchOpen] = useState(false);
  const [helpOpen, setHelpOpen] = useState(false);
  const [query, setQuery] = useState("");

  const { data } = useQuery({
    queryKey: ["forecast-latest", horizon],
    queryFn: () => fetchForecastLatest(horizon),
  });

  // W14 & C6: Keyboard shortcuts ignore form controls / contenteditable
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setSearchOpen((v) => !v);
        return;
      }
      if (e.key === "Escape") {
        setSearchOpen(false);
        setHelpOpen(false);
        return;
      }
      if (isTypingTarget(e.target)) return;

      if (e.key === "1") setHorizon(5);
      else if (e.key === "2") setHorizon(15);
      else if (e.key === "3") setHorizon(60);
      else if (e.key.toLowerCase() === "c") toggleCompareAtr();
      else if (e.key.toLowerCase() === "l") {
        const el = document.getElementById("level-checker-input");
        if (el) el.focus();
      } else if (e.key === "?") {
        e.preventDefault();
        setHelpOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setHorizon, toggleCompareAtr]);

  const filteredPairs = PAIRS.filter((p) =>
    p.toLowerCase().includes(query.toLowerCase())
  );

  return (
    <div className="min-h-screen flex flex-col bg-[var(--bg)] text-[var(--text)]">
      {/* Top Bar */}
      <header className="sticky top-0 z-40 border-b border-[var(--border)] bg-[var(--panel)]/95 backdrop-blur">
        <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-2.5">
          <div className="flex items-center gap-3">
            <Link href="/" className="flex items-center gap-2 font-semibold tracking-tight">
              <Activity className="h-4 w-4 text-[var(--accent)]" />
              <span>FX Move Forecast</span>
            </Link>
            {data && (
              <DataStatusBadge
                status={data.data_status}
                generatedAt={data.generated_at}
              />
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Horizon segmented control */}
            <div
              role="group"
              aria-label="Forecast horizon"
              className="inline-flex rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--bg)] p-0.5"
            >
              {([5, 15, 60] as HorizonMin[]).map((h) => (
                <button
                  key={h}
                  type="button"
                  onClick={() => setHorizon(h)}
                  className={cn(
                    "rounded-[4px] px-2.5 py-1 text-xs font-medium tabular-nums transition-colors cursor-pointer",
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
              size="sm"
              variant="secondary"
              onClick={() => setSearchOpen(true)}
              title="Search pairs (Ctrl+K)"
            >
              <Search className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Pairs</span>
              <kbd className="hidden sm:inline rounded border border-[var(--border)] px-1 text-[10px] text-[var(--text-muted)]">
                ⌘K
              </kbd>
            </Button>

            <button
              type="button"
              onClick={() => setUseLocalTime(!useLocalTime)}
              className="rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--elev-2)] px-2 py-1 text-xs text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer"
              title="Toggle local vs UTC time"
            >
              {useLocalTime ? "Local" : "UTC"}
            </button>

            <Button
              size="sm"
              variant="ghost"
              onClick={() => setHelpOpen(true)}
              aria-label="Keyboard shortcuts"
              title="Keyboard shortcuts (?)"
            >
              <HelpCircle className="h-4 w-4" />
            </Button>

            <Button
              size="sm"
              variant="ghost"
              onClick={toggleTheme}
              aria-label="Toggle theme"
            >
              {theme === "dark" ? (
                <Sun className="h-4 w-4" />
              ) : (
                <Moon className="h-4 w-4" />
              )}
            </Button>
          </div>
        </div>
      </header>

      {/* Body with Desktop Left Rail */}
      <div className="flex flex-1">
        <aside
          aria-label="Sidebar navigation"
          className="hidden md:flex w-52 shrink-0 flex-col border-r border-[var(--border)] bg-[var(--panel)] px-3 py-4 gap-1"
        >
          {NAV.map((item) => {
            const Icon = item.icon;
            const href = item.href.startsWith("/pair")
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
                  "flex items-center gap-2.5 rounded-[var(--radius-sm)] px-3 py-2 text-sm transition-colors",
                  active
                    ? "bg-[var(--elev-2)] text-[var(--text)] font-medium border border-[var(--border)]"
                    : "text-[var(--text-muted)] hover:text-[var(--text)] hover:bg-[var(--elev-2)]/50"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </Link>
            );
          })}
        </aside>

        <main className="flex-1 min-w-0 px-4 py-6 pb-20 md:pb-8 max-w-7xl mx-auto w-full">
          {(IS_REPLAY_MODE || data?.data_status === "replay") && (
            <div
              role="status"
              data-testid="replay-banner"
              className="mb-5 rounded-lg border border-[var(--warn)] bg-[var(--elev-2)] px-4 py-3 text-sm"
            >
              <strong className="text-[var(--text)]">Historical replay, not live.</strong>{" "}
              <span className="text-[var(--text-muted)]">
                Every number on this site is a past forecast, with data through{" "}
                <span className="tabular-nums text-[var(--text)]">
                  {data?.generated_at ? data.generated_at.slice(0, 10) : "2025-12-31"}
                </span>
                . Nothing here reflects today&apos;s market.
              </span>
            </div>
          )}
          {children}
        </main>
      </div>

      {/* Mobile Bottom Tab Bar (D2: >= 44px tap targets) */}
      <nav
        aria-label="Mobile navigation"
        className="md:hidden fixed bottom-0 inset-x-0 z-40 flex items-center justify-around border-t border-[var(--border)] bg-[var(--panel)]/95 backdrop-blur px-1 py-1"
      >
        {NAV.slice(0, 5).map((item) => {
          const Icon = item.icon;
          const href = item.href.startsWith("/pair")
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
                "flex min-h-[44px] min-w-[44px] flex-col items-center justify-center gap-0.5 rounded-[var(--radius-sm)] px-2 text-[11px]",
                active ? "text-[var(--accent)] font-medium" : "text-[var(--text-muted)]"
              )}
            >
              <Icon className="h-4 w-4" />
              <span>{item.shortLabel}</span>
            </Link>
          );
        })}
      </nav>

      {/* Section 8 Legal Footer */}
      <footer className="border-t border-[var(--border)] bg-[var(--panel)] px-4 py-4 mb-14 md:mb-0">
        <div className="mx-auto max-w-7xl flex flex-col sm:flex-row items-start sm:items-center justify-between gap-2 text-xs text-[var(--text-muted)]">
          <p>
            Information only, not financial advice. Forecasts the size of price moves, not their direction. Past hit rates do not guarantee future results. Trading currencies carries risk of loss.
          </p>
          <Link href="/methodology" className="text-[var(--accent-text,var(--accent))] underline underline-offset-2 shrink-0">
            Methodology &amp; limits
          </Link>
        </div>
      </footer>

      {/* Cmd/Ctrl+K Pair Command Palette */}
      {searchOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Jump to currency pair"
          className="fixed inset-0 z-50 flex items-start justify-center bg-black/60 pt-24 px-4"
          onClick={() => setSearchOpen(false)}
        >
          <div
            className="w-full max-w-md rounded-[var(--radius-md)] border border-[var(--border)] bg-[var(--elev-2)] p-3 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Jump to pair (e.g. EURUSD, USDJPY)..."
              className="w-full rounded-[var(--radius-sm)] border border-[var(--border)] bg-[var(--bg)] px-3 py-2 text-sm text-[var(--text)] outline-none"
            />
            <div className="mt-2 divide-y divide-[var(--border)]">
              {filteredPairs.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => {
                    setSelectedPair(p);
                    setSearchOpen(false);
                    setQuery("");
                    router.push(`/pair/${p}`);
                  }}
                  className="flex w-full items-center justify-between px-3 py-2.5 text-left text-sm hover:bg-[var(--elev-3)] rounded-[var(--radius-sm)] cursor-pointer"
                >
                  <span className="font-mono font-medium">{p}</span>
                  <span className="text-xs text-[var(--text-muted)]">Open chart →</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Keyboard Shortcuts Sheet (C6) */}
      {helpOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Keyboard shortcuts"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 px-4"
          onClick={() => setHelpOpen(false)}
        >
          <div
            className="w-full max-w-sm rounded-[var(--radius-md)] border border-[var(--border)] bg-[var(--elev-2)] p-4 shadow-2xl space-y-3"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold">Keyboard shortcuts</h2>
              <button
                type="button"
                onClick={() => setHelpOpen(false)}
                aria-label="Close shortcuts"
                className="text-[var(--text-muted)] hover:text-[var(--text)] cursor-pointer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <ul className="space-y-1.5 text-xs text-[var(--text-muted)]">
              <li className="flex justify-between"><span>Search pairs</span><kbd className="font-mono">⌘K / Ctrl+K</kbd></li>
              <li className="flex justify-between"><span>Horizon 5m / 15m / 60m</span><kbd className="font-mono">1 / 2 / 3</kbd></li>
              <li className="flex justify-between"><span>Toggle ATR comparison</span><kbd className="font-mono">C</kbd></li>
              <li className="flex justify-between"><span>Focus level checker</span><kbd className="font-mono">L</kbd></li>
              <li className="flex justify-between"><span>Show this help</span><kbd className="font-mono">?</kbd></li>
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
