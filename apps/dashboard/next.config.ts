import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  transpilePackages: ["@coopfuturo/contracts"]
};

export default nextConfig;
