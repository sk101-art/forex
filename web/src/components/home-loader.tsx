"use client";

import dynamic from "next/dynamic";
import { Card, Skeleton } from "@/components/ui/primitives";

const HomeClient = dynamic(() => import("./home-client"), {
  ssr: false,
  loading: () => (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
      {Array.from({ length: 6 }).map((_, i) => (
        <Card key={i} className="p-4 space-y-3">
          <Skeleton className="h-5 w-28" />
          <Skeleton className="h-8 w-40" />
          <Skeleton className="h-4 w-full" />
        </Card>
      ))}
    </div>
  ),
});

export function HomeLoader() {
  return <HomeClient />;
}
