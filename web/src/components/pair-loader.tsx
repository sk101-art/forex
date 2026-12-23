"use client";

import dynamic from "next/dynamic";
import { Card, Skeleton } from "@/components/ui/primitives";

const PairClient = dynamic(() => import("./pair-client"), {
  ssr: false,
  loading: () => (
    <div className="space-y-4">
      <Skeleton className="h-10 w-64" />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <Card className="p-4 lg:col-span-8">
          <Skeleton className="h-[460px] w-full" />
        </Card>
        <div className="space-y-4 lg:col-span-4">
          <Skeleton className="h-44 w-full" />
          <Skeleton className="h-44 w-full" />
        </div>
      </div>
    </div>
  ),
});

export function PairLoader({ pair }: { pair: string }) {
  return <PairClient pair={pair} />;
}
