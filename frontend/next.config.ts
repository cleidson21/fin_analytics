import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  distDir: process.env.FIN_E2E_NEXT_DIST ||
    (process.env.NODE_ENV === "development" ? ".next-dev-local" : ".next"),
  // Keep synthetic visual baselines free from Next's development overlay.
  devIndicators: process.env.FIN_E2E_NEXT_DIST ? false : undefined,
  async redirects() {
    return [
      {
        source: '/goals',
        destination: '/wealth-intelligence/goals',
        permanent: false,
      },
      {
        source: '/governance/transactions',
        destination: '/governance/data?tab=transactions',
        permanent: true,
      },
      {
        source: '/governance/positions',
        destination: '/governance/data?tab=positions',
        permanent: true,
      },
      {
        source: '/governance/dividends',
        destination: '/governance/data?tab=dividends',
        permanent: true,
      },
    ];
  },
};

export default nextConfig;
