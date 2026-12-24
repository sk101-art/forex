import type { NextConfig } from "next";

// GITHUB_PAGES=1 builds a static site for https://sk101-art.github.io/forex/ (no server; replay data only).
const pages = process.env.GITHUB_PAGES === "1";
const basePath = pages ? "/forex" : "";

const nextConfig: NextConfig = {
  // Cache Components and Partial Prefetching are not supported with static export.
  cacheComponents: !pages,
  partialPrefetching: !pages,
  ...(pages
    ? { output: "export", basePath, trailingSlash: true, images: { unoptimized: true } }
    : {}),
  env: { NEXT_PUBLIC_BASE_PATH: basePath },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
