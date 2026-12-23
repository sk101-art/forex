import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatPrice(pair: string, price: number): string {
  return pair.includes("JPY") ? price.toFixed(3) : price.toFixed(5);
}

export function pipSize(pair: string): number {
  return pair.includes("JPY") ? 0.01 : 0.0001;
}

export function formatTime(isoOrUnix: string | number, useLocal: boolean): string {
  const d = typeof isoOrUnix === "number" ? new Date(isoOrUnix * 1000) : new Date(isoOrUnix);
  if (useLocal) {
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  return d.toISOString().slice(11, 16) + " UTC";
}
