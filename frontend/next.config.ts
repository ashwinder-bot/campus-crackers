import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Static export: the FastAPI container serves these files, so one service hosts the whole app.
  output: "export",
  trailingSlash: true,
  /* config options here */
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
