import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  reactCompiler: true,
  // Empacota o mínimo necessário p/ rodar em produção no container (Dockerfile).
  output: "standalone",
};

export default nextConfig;
