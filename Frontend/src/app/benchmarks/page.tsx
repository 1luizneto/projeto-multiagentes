"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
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
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger, TooltipProvider } from "@/components/ui/tooltip";
import { IsoModel } from "@/components/iso-model";
import { fetchAPI } from "@/lib/api";

type Bench = {
  id: string;
  name: string;
  status: string;
  slm_models?: string[];
  hardware_profiles?: number[];
};

export default function BenchmarksListPage() {
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [benchmarks, setBenchmarks] = useState<Bench[]>([]);
  const [progressMap, setProgressMap] = useState<Record<string, number>>({});
  const [modelsMap, setModelsMap] = useState<Record<string, string>>({});
  const [hardwareMap, setHardwareMap] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(true);

  const fetchDependencies = async () => {
    try {
      const [models, hw] = await Promise.all([
        fetchAPI("/benchmarks/modelos/"),
        fetchAPI("/hardware-profiles/"),
      ]);
      if (models) {
        setModelsMap(models.reduce((acc: Record<string, string>, m: { id: string; name: string }) => ({ ...acc, [m.id]: m.name }), {}));
      }
      if (hw) {
        setHardwareMap(hw.reduce((acc: Record<string, string>, h: { id: number; name: string }) => ({ ...acc, [h.id]: h.name }), {}));
      }
    } catch (error) {
      console.error("Erro ao buscar dependências", error);
    }
  };

  const fetchBenchmarks = async () => {
    try {
      const data: Bench[] = await fetchAPI("/benchmarks/benchmarks/");
      setBenchmarks(data);
      data.forEach(async (bench) => {
        if (bench.status === "RUNNING") {
          try {
            const progData = await fetchAPI(`/benchmarks/benchmarks/${bench.id}/progresso/`);
            const percentage = progData?.percentage ?? (progData?.total ? Math.round((progData.completed / progData.total) * 100) : 0);
            setProgressMap((prev) => ({ ...prev, [bench.id]: percentage }));
          } catch {
            /* ignore */
          }
        }
      });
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

  return (
    <TooltipProvider delayDuration={300}>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="mx-auto max-w-7xl space-y-8 p-6 md:p-12">
        <header className="flex flex-col items-start justify-between gap-4 md:flex-row md:items-center">
          <div>
            <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
              <Activity className="h-8 w-8 text-primary" />
              BENCHMARKS
            </h1>
            <p className="mt-1 font-mono text-sm font-medium uppercase tracking-wider text-muted-foreground">
              Jobs de inferência em perfis edge
            </p>
          </div>
          <div className="flex items-center gap-2">
            <div className="flex rounded-sm border-2 border-border bg-card p-1">
              <Button variant={viewMode === "list" ? "secondary" : "ghost"} size="icon" onClick={() => setViewMode("list")} className="h-8 w-8 rounded-sm">
                <List className="h-4 w-4" />
              </Button>
              <Button variant={viewMode === "grid" ? "secondary" : "ghost"} size="icon" onClick={() => setViewMode("grid")} className="h-8 w-8 rounded-sm">
                <LayoutGrid className="h-4 w-4" />
              </Button>
            </div>
            <Link href="/benchmarks/novo">
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button variant="outline" size="icon" className="rounded-sm border-2 border-border hover:border-primary hover:bg-primary hover:text-primary-foreground">
                    <Plus className="h-4 w-4" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="bottom" className="font-mono text-[10px] uppercase">Nova execução</TooltipContent>
              </Tooltip>
            </Link>
          </div>
        </header>

        {isLoading ? (
          <div className="flex justify-center p-12">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
          </div>
        ) : benchmarks.length === 0 ? (
          <div className="rounded-sm border-2 border-dashed border-border bg-secondary/10 py-20 text-center">
            <p className="font-mono text-muted-foreground">&gt; 0 jobs_found.log</p>
          </div>
        ) : (
          <motion.div layout className={`grid gap-6 ${viewMode === "grid" ? "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3" : "grid-cols-1"}`}>
            <AnimatePresence>
              {benchmarks.map((bench) => {
                const isRunning = bench.status === "RUNNING";
                const isFailed = bench.status === "FAILED" || bench.status === "CANCELLED";
                const progress = progressMap[bench.id] || 0;

                // Variáveis criadas corretamente no plural
                const modelNames = bench.slm_models?.length
                  ? bench.slm_models.map((m: any) => m.name || modelsMap[m] || m).join(", ")
                  : "—";

                const hwNames = bench.hardware_profiles?.length
                  ? bench.hardware_profiles.map((h: any) => h.name || hardwareMap[h] || h).join(", ")
                  : "—";

                return (
                  <Link href={`/benchmarks/${bench.id}`} key={bench.id}>
                    <motion.div
                      layout
                      initial={{ opacity: 0, scale: 0.97 }}
                      animate={{ opacity: 1, scale: 1 }}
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
                        ) : (
                          <CheckCircle2 className="h-3 w-3 text-muted-foreground" />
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
                        <div className="absolute inset-0 flex flex-col justify-end bg-card/90 p-4 opacity-0 backdrop-blur-sm transition-opacity group-hover:opacity-100">
                          <div className="mb-3 flex items-start justify-between">
                            <span className="truncate font-mono text-xs font-bold uppercase text-primary">{bench.name}</span>
                            <ArrowRight className="h-4 w-4 shrink-0 text-muted-foreground" />
                          </div>
                          {isRunning ? (
                            <>
                              <div className="mb-1 flex justify-between font-mono text-[10px] uppercase text-muted-foreground">
                                <span>Running</span>
                                <span>{progress}%</span>
                              </div>
                              <div className="h-1.5 overflow-hidden rounded-full border border-border bg-muted">
                                <div className="h-full bg-primary transition-all" style={{ width: `${progress}%` }} />
                              </div>
                            </>
                          ) : (
                            <div className="space-y-1.5 border-t border-border/50 pt-2 font-mono text-xs text-muted-foreground">
                              <div className="flex items-center gap-2 truncate">
                                {/* Corrigido: Usando plural como declarado acima */}
                                <BrainCircuit className="h-3 w-3 text-primary" /> {modelNames}
                              </div>
                              <div className="flex items-center gap-2 truncate">
                                {/* Corrigido: Usando plural como declarado acima */}
                                <Server className="h-3 w-3 text-primary" /> {hwNames}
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
        )}
      </motion.div>
    </TooltipProvider>
  );
}
