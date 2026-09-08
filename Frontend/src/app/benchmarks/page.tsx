"use client";

import React, { useState, useEffect, useMemo } from "react";
import { usePersistentState } from "@/hooks/use-persistent-state";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  Plus,
  LayoutGrid,
  List,
  CheckCircle2,
  Loader2,
  BrainCircuit,
  Server,
  ArrowRight,
  AlertCircle,
  Clock,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { IsoModel } from "@/components/iso-model";
import { fetchAPI } from "@/lib/api";
import { formatModelDisplayName } from "@/lib/utils";

type Bench = {
  id: string;
  name: string;
  status: string;
  slm_models?: Array<{ id?: string; name: string; tag?: string } | string>;
  hardware_profiles?: Array<{ id?: number; name: string } | number>;
  number_of_executions?: number;
  created_at?: string;
};

type SlmModelItem = {
  id: string;
  name: string;
  tag: string;
};

type HardwareProfileItem = {
  id: number;
  name: string;
};

export default function BenchmarksListPage() {
  const router = useRouter();
  const [viewMode, setViewMode] = usePersistentState<"grid" | "list">("viewMode:benchmarks", "grid");
  const [benchmarks, setBenchmarks] = useState<Bench[]>([]);
  const [progressMap, setProgressMap] = useState<Record<string, { completed: number; total: number; percentage: number }>>({});
  const [modelsMap, setModelsMap] = useState<Record<string, SlmModelItem>>({});
  const [hardwareMap, setHardwareMap] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(true);

  const fetchDependencies = async () => {
    try {
      const [models, hw] = await Promise.all([
        fetchAPI("/benchmarks/modelos/").catch(() => []),
        fetchAPI("/hardware-profiles/").catch(() => []),
      ]);
      if (Array.isArray(models)) {
        setModelsMap(
          models.reduce((acc: Record<string, SlmModelItem>, m: SlmModelItem) => ({ ...acc, [m.id]: m, [m.name]: m }), {})
        );
      }
      if (Array.isArray(hw)) {
        setHardwareMap(
          hw.reduce((acc: Record<string, string>, h: HardwareProfileItem) => ({ ...acc, [h.id]: h.name }), {})
        );
      }
    } catch (error) {
      console.error("Erro ao buscar dependências", error);
    }
  };

  const fetchBenchmarks = async () => {
    try {
      const data: Bench[] = await fetchAPI("/benchmarks/benchmarks/");
      if (Array.isArray(data)) {
        setBenchmarks(data);
        data.forEach(async (bench) => {
          if (bench.status === "RUNNING") {
            try {
              const progData = await fetchAPI(`/benchmarks/benchmarks/${bench.id}/progresso/`);
              const completed = progData?.completed ?? 0;
              const total = progData?.total ?? progData?.total_executions ?? 0;
              const percentage = progData?.percentage ?? (total ? Math.round((completed / total) * 100) : 0);
              setProgressMap((prev) => ({
                ...prev,
                [bench.id]: { completed, total, percentage },
              }));
            } catch {
              /* ignore */
            }
          }
        });
      }
    } catch (error) {
      console.error("Erro ao buscar benchmarks", error);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDependencies().then(() => fetchBenchmarks());
    const interval = setInterval(fetchBenchmarks, 4000);
    return () => clearInterval(interval);
  }, []);

  const resolveModelName = (modelItem: { id?: string; name: string; tag?: string } | string) => {
    if (typeof modelItem === "object" && modelItem !== null) {
      return formatModelDisplayName(modelItem.name, modelItem.tag);
    }
    const found = modelsMap[modelItem];
    if (found) {
      return formatModelDisplayName(found.name, found.tag);
    }
    return String(modelItem);
  };

  const resolveHwName = (hwItem: { id?: number; name: string } | number) => {
    if (typeof hwItem === "object" && hwItem !== null) {
      return hwItem.name;
    }
    return hardwareMap[String(hwItem)] || String(hwItem);
  };

  return (
    <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} className="mx-auto max-w-7xl space-y-8 p-6 md:p-12">
      <header className="flex flex-col items-start justify-between gap-4 border-b-2 border-border pb-6 sm:flex-row sm:items-center">
        <div>
          <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
            <Activity className="h-8 w-8 text-primary" />
            BENCHMARKS
          </h1>
          <p className="mt-1 font-mono text-sm font-medium uppercase tracking-wider text-muted-foreground">
            Jobs de inferência em perfis edge
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex rounded-sm border border-border bg-secondary p-1 shadow-sm">
            <Button
              variant={viewMode === "list" ? "default" : "ghost"}
              size="icon"
              onClick={() => setViewMode("list")}
              className="h-8 w-8 rounded-sm transition-colors"
            >
              <List className="h-4 w-4" />
            </Button>
            <Button
              variant={viewMode === "grid" ? "default" : "ghost"}
              size="icon"
              onClick={() => setViewMode("grid")}
              className="h-8 w-8 rounded-sm transition-colors"
            >
              <LayoutGrid className="h-4 w-4" />
            </Button>
          </div>
          <Link href="/benchmarks/novo">
            <Button className="gap-2 rounded-sm border-2 border-primary font-mono text-xs font-bold uppercase tracking-wider shadow-sm">
              <Plus className="h-4 w-4" /> NEW BENCHMARK
            </Button>
          </Link>
        </div>
      </header>

      {isLoading ? (
        <div className="flex justify-center p-12">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      ) : benchmarks.length === 0 ? (
        <div className="rounded-sm border-2 border-dashed border-border bg-secondary/10 py-20 text-center">
          <p className="font-mono text-xs text-muted-foreground">Nenhum benchmark registrado.</p>
        </div>
      ) : viewMode === "grid" ? (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-3"
        >
          <AnimatePresence>
            {benchmarks.map((bench) => {
              const isRunning = bench.status === "RUNNING";
              const isCompleted = bench.status === "COMPLETED";
              const isFailed = bench.status === "FAILED" || bench.status === "CANCELLED";
              const progInfo = progressMap[bench.id];
              const progress = progInfo?.percentage ?? 0;

              const modelNames = bench.slm_models?.length
                ? bench.slm_models.map(resolveModelName).join(" • ")
                : "—";

              const hwNames = bench.hardware_profiles?.length
                ? bench.hardware_profiles.map(resolveHwName).join(" • ")
                : "—";

              return (
                <Link href={`/benchmarks/${bench.id}`} key={bench.id}>
                  <motion.div
                    whileHover={{ scale: 1.02 }}
                    transition={{ type: "spring", stiffness: 350, damping: 25 }}
                    className="group relative flex h-full cursor-pointer flex-col overflow-hidden rounded-sm border-2 border-border bg-card shadow-sm transition-colors hover:border-primary/50"
                  >
                    <div className="flex h-6 items-center justify-between border-b border-border bg-muted/50 px-3">
                      <span className="truncate font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                        {bench.name.toLowerCase().replace(/\s+/g, "-")}.job
                      </span>
                      {isRunning ? (
                        <Loader2 className="h-3 w-3 animate-spin text-primary" />
                      ) : isFailed ? (
                        <AlertCircle className="h-3 w-3 text-destructive" />
                      ) : isCompleted ? (
                        <CheckCircle2 className="h-3 w-3 text-emerald-500" />
                      ) : (
                        <Clock className="h-3 w-3 text-muted-foreground" />
                      )}
                    </div>
                    <div className="relative aspect-video bg-background">
                      <div
                        className="absolute inset-0 opacity-[0.03]"
                        style={{
                          backgroundImage:
                            "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)",
                          backgroundSize: "16px 16px",
                        }}
                      />
                      <div className="absolute inset-0 flex items-center justify-center transition-opacity group-hover:opacity-0">
                        <IsoModel variant="brain" size="md" />
                      </div>
                      <div className="absolute inset-0 flex flex-col justify-end bg-card/95 p-4 opacity-0 backdrop-blur-sm transition-opacity group-hover:opacity-100 font-mono">
                        <div className="mb-3 flex items-start justify-between">
                          <span className="truncate text-xs font-bold uppercase text-primary">{bench.name}</span>
                          <ArrowRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                        </div>
                        {isRunning ? (
                          <>
                            <div className="mb-1 flex justify-between text-[10px] uppercase text-muted-foreground">
                              <span>Progresso</span>
                              <span>{progress}%</span>
                            </div>
                            <div className="h-1.5 overflow-hidden rounded-full border border-border bg-muted">
                              <div className="h-full bg-primary transition-all" style={{ width: `${progress}%` }} />
                            </div>
                          </>
                        ) : (
                          <div className="space-y-1.5 border-t border-border/50 pt-2 text-xs text-muted-foreground">
                            <div className="flex items-center gap-2 truncate">
                              <BrainCircuit className="h-3.5 w-3.5 text-primary shrink-0" />
                              <span className="truncate">{modelNames}</span>
                            </div>
                            <div className="flex items-center gap-2 truncate">
                              <Server className="h-3.5 w-3.5 text-primary shrink-0" />
                              <span className="truncate">{hwNames}</span>
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </motion.div>
                </Link>
              );
            })}
          </AnimatePresence>
        </motion.div>
      ) : (
        /* Modo Lista de Alta Densidade / Tabela Compacta */
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="overflow-hidden rounded-sm border border-border bg-card shadow-sm"
        >
          <div className="flex h-8 items-center border-b border-border bg-muted/50 px-4">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
              benchmarks_jobs.db
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-xs">
              <thead className="border-b border-border bg-muted/30 text-[10px] uppercase tracking-wider text-muted-foreground">
                <tr>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Nome do Job</th>
                  <th className="px-4 py-3">Modelos SLM</th>
                  <th className="px-4 py-3">Perfis Edge</th>
                  <th className="px-4 py-3">Progresso / Execuções</th>
                  <th className="px-4 py-3 text-right">Ação</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border/50">
                {benchmarks.map((bench) => {
                  const isRunning = bench.status === "RUNNING";
                  const isCompleted = bench.status === "COMPLETED";
                  const isFailed = bench.status === "FAILED" || bench.status === "CANCELLED";
                  const progInfo = progressMap[bench.id];
                  const progress = progInfo?.percentage ?? 0;

                  const modelNames = bench.slm_models?.length
                    ? bench.slm_models.map(resolveModelName).join(", ")
                    : "—";

                  const hwNames = bench.hardware_profiles?.length
                    ? bench.hardware_profiles.map(resolveHwName).join(", ")
                    : "—";

                  return (
                    <tr
                      key={bench.id}
                      onClick={() => router.push(`/benchmarks/${bench.id}`)}
                      className="cursor-pointer transition-colors hover:bg-secondary/40"
                    >
                      <td className="px-4 py-3">
                        <Badge
                          variant={
                            isRunning ? "default" : isCompleted ? "outline" : isFailed ? "destructive" : "secondary"
                          }
                          className={`font-mono text-[10px] uppercase ${
                            isCompleted ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-500 font-bold" : ""
                          }`}
                        >
                          {isRunning && <Loader2 className="h-3 w-3 animate-spin mr-1" />}
                          {bench.status}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 font-semibold text-foreground">{bench.name}</td>
                      <td className="px-4 py-3 text-muted-foreground max-w-[200px] truncate" title={modelNames}>
                        <div className="flex items-center gap-1.5 truncate">
                          <BrainCircuit className="h-3.5 w-3.5 text-primary shrink-0" />
                          <span className="truncate">{modelNames}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-muted-foreground max-w-[180px] truncate" title={hwNames}>
                        <div className="flex items-center gap-1.5 truncate">
                          <Server className="h-3.5 w-3.5 text-muted-foreground shrink-0" />
                          <span className="truncate">{hwNames}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3 font-mono text-muted-foreground">
                        {isRunning ? (
                          <div className="flex items-center gap-2 max-w-[120px]">
                            <div className="h-1.5 flex-1 overflow-hidden rounded-full border border-border bg-muted">
                              <div className="h-full bg-primary transition-all" style={{ width: `${progress}%` }} />
                            </div>
                            <span className="text-[10px]">{progress}%</span>
                          </div>
                        ) : (
                          <span className="text-xs">
                            {bench.number_of_executions ? `${bench.number_of_executions} reps` : "—"}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          className="h-7 text-xs font-mono uppercase tracking-wider text-muted-foreground hover:text-primary hover:bg-primary/10"
                        >
                          Detalhes
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </motion.div>
      )}
    </motion.div>
  );
}

