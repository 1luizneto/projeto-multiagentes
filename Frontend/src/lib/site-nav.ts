export type SiteRoute = {
  href: string;
  title: string;
  sysPath: string;
  keywords: string[];
  group: "Pages";
};

export const SITE_ROUTES: SiteRoute[] = [
  {
    href: "/",
    title: "Dashboard",
    sysPath: "/SYS/DASHBOARD",
    keywords: ["home", "inicio", "painel", "welcome"],
    group: "Pages",
  },
  {
    href: "/hardware",
    title: "Hardware Profiles",
    sysPath: "/SYS/ENV/EDGE_DEVICES",
    keywords: ["perfil", "cpu", "ram", "edge", "devices"],
    group: "Pages",
  },
  {
    href: "/hardware/novo",
    title: "Novo perfil",
    sysPath: "/SYS/ENV/EDGE_DEVICES/CREATE",
    keywords: ["criar", "add", "hardware"],
    group: "Pages",
  },
  {
    href: "/benchmarks",
    title: "Benchmarks",
    sysPath: "/SYS/TASKS/BENCHMARKS",
    keywords: ["execucao", "job", "suite", "ollama"],
    group: "Pages",
  },
  {
    href: "/benchmarks/novo",
    title: "Nova execução",
    sysPath: "/SYS/TASKS/BENCHMARKS/CREATE",
    keywords: ["criar", "run", "lancar"],
    group: "Pages",
  },
  {
    href: "/prompts",
    title: "Prompts",
    sysPath: "/SYS/LIB/PROMPTS",
    keywords: ["texto", "vlm", "slm", "suite"],
    group: "Pages",
  },
  {
    href: "/resultados",
    title: "Resultados",
    sysPath: "/SYS/REPORTS/RESULTADOS",
    keywords: ["benchmarks finalizados", "metricas", "ttft", "ram", "qualidade", "avaliar", "export", "csv"],
    group: "Pages",
  },
  {
    href: "/comparar",
    title: "Comparar",
    sysPath: "/SYS/REPORTS/COMPARE",
    keywords: ["matriz", "grafico", "tradeoff", "pareto", "benchmark_a", "benchmark_b"],
    group: "Pages",
  },
];

export function resolveSysPath(pathname: string): string {
  const exact = SITE_ROUTES.find((r) => r.href === pathname);
  if (exact) return exact.sysPath;

  if (pathname.startsWith("/hardware/")) {
    const id = pathname.split("/")[2];
    return `/SYS/ENV/EDGE_DEVICES/${id?.toUpperCase() ?? "CFG"}`;
  }
  if (pathname.startsWith("/benchmarks/")) {
    const id = pathname.split("/")[2];
    return `/SYS/TASKS/BENCHMARKS/${id?.slice(0, 10).toUpperCase() ?? "RUN"}`;
  }
  if (pathname.startsWith("/resultados/")) {
    const id = pathname.split("/")[2];
    return `/SYS/REPORTS/RESULTADOS/${id?.slice(0, 10).toUpperCase() ?? "VIEW"}`;
  }
  return pathname.toUpperCase() || "/SYS";
}

export function matchesQuery(route: SiteRoute, query: string) {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return (
    route.title.toLowerCase().includes(q) ||
    route.sysPath.toLowerCase().includes(q) ||
    route.keywords.some((k) => k.includes(q))
  );
}
