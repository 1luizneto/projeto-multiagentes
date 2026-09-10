"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import { BarChart3, ArrowRight, Loader2, CheckCircle2, Layers } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { fetchAPI } from "@/lib/api";

// FR-001/FR-002 — lista de benchmarks finalizados; filtro por
// status === "COMPLETED" aplicado no cliente (research.md Decisão 2:
// BenchmarkViewSet não tem filtro de status via query param).
type BenchmarkItem = {
  id: string;
  name: string;
  status: string;
  created_at?: string;
  number_of_executions?: number;
};

function formatDate(iso?: string) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" });
  } catch {
    return iso;
  }
}

export default function ResultadosListaPage() {
  const [benchmarks, setBenchmarks] = useState<BenchmarkItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    fetchAPI("/benchmarks/benchmarks/")
      .then((data) => {
        if (mounted && Array.isArray(data)) setBenchmarks(data);
      })
      .catch((err) => console.error("Erro ao carregar benchmarks:", err))
      .finally(() => mounted && setIsLoading(false));
    return () => {
      mounted = false;
    };
  }, []);

  const finished = useMemo(
    () =>
      [...benchmarks]
        .filter((b) => b.status === "COMPLETED")
        .sort((a, b) => String(b.created_at).localeCompare(String(a.created_at))),
    [benchmarks]
  );

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-5xl space-y-8 p-6 md:p-12"
    >
      <header className="border-b-2 border-border pb-6">
        <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
          <BarChart3 className="h-8 w-8 text-primary" />
          RESULTADOS
        </h1>
        <p className="mt-1 max-w-xl font-mono text-sm uppercase tracking-wider text-muted-foreground">
          Benchmarks concluídos — telemetria detalhada e matriz comparativa de inferência edge
        </p>
      </header>

      {isLoading ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      ) : finished.length === 0 ? (
        // G1 (Edge Case spec.md) — estado vazio explícito, nunca uma
        // lista/tabela em branco sem explicação.
        <div className="rounded-sm border-2 border-dashed border-border bg-card/50 p-10 text-center font-mono">
          <BarChart3 className="mx-auto h-8 w-8 text-muted-foreground/60 mb-2" />
          <p className="text-sm font-semibold text-foreground">Nenhum benchmark finalizado ainda</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Assim que uma execução de benchmark for concluída, ela aparece aqui com os resultados completos.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {finished.map((b) => (
            <Link key={b.id} href={`/resultados/${b.id}`} className="group block">
              <div className="rounded-sm border-2 border-border bg-card p-5 transition-colors group-hover:border-primary/60">
                <div className="flex items-start justify-between gap-3">
                  <h2 className="font-semibold text-foreground">{b.name}</h2>
                  <Badge
                    variant="outline"
                    className="shrink-0 gap-1 border-emerald-500/30 bg-emerald-500/10 font-mono text-[10px] uppercase text-emerald-600 dark:text-emerald-400"
                  >
                    <CheckCircle2 className="h-3 w-3" /> Concluído
                  </Badge>
                </div>
                <div className="mt-3 flex items-center justify-between font-mono text-xs text-muted-foreground">
                  <span className="flex items-center gap-1.5">
                    <Layers className="h-3.5 w-3.5" /> {b.number_of_executions ?? "—"} execuções
                  </span>
                  <span>{formatDate(b.created_at)}</span>
                </div>
                <div className="mt-4 flex items-center gap-1.5 font-mono text-xs font-semibold uppercase tracking-wider text-primary opacity-0 transition-opacity group-hover:opacity-100">
                  Ver resultados <ArrowRight className="h-3.5 w-3.5" />
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </motion.div>
  );
}
