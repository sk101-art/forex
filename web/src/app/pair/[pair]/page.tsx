import { PairLoader } from "@/components/pair-loader";

export default async function PairPage({
  params,
}: {
  params: Promise<{ pair: string }>;
}) {
  const { pair } = await params;
  return <PairLoader pair={pair.toUpperCase()} />;
}
