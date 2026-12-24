import { PairLoader } from "@/components/pair-loader";

const PAIRS = ["EURUSD", "GBPUSD", "USDJPY", "AUDUSD", "USDCHF", "EURGBP"];

// Pre-render every pair so the site works as a static export (GitHub Pages).
export function generateStaticParams() {
  return PAIRS.flatMap((p) => [{ pair: p }, { pair: p.toLowerCase() }]);
}

export default async function PairPage({
  params,
}: {
  params: Promise<{ pair: string }>;
}) {
  const { pair } = await params;
  return <PairLoader pair={pair.toUpperCase()} />;
}
