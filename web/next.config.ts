import type { NextConfig } from "next";

const api = process.env.API_ORIGIN || "http://127.0.0.1:8000";
const config: NextConfig = {
  output: "standalone",
  devIndicators: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: api + "/api/:path*" }];
  },
};
export default config;
