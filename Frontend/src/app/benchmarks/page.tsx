"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  Activity, Plus, LayoutGrid, List, CheckCircle2, Loader2, BrainCircuit, Server, ArrowRight, AlertCircle
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { fetchAPI } from "@/lib/api"; // <-- Ajuste o caminho conforme seu projeto

export default function BenchmarksListPage() {
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [benchmarks, setBenchmarks] = useState<any[]>([]);
  const [progressMap, setProgressMap] = useState<Record<string, number>>({});
  const [modelsMap, setModelsMap] = useState<Record<string, string>>({});
  const [hardwareMap, setHardwareMap] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(true);

  const fetchDependencies = async () => {
    try {
      const [models, hw] = await Promise.all([
        fetchAPI("/benchmarks/modelos/"),
        fetchAPI("/hardware-profiles/")
      ]);

      if (models) {
        setModelsMap(models.reduce((acc: any, m: any) => ({ ...acc, [m.id]: m.name }), {}));
      }
      if (hw) {
        setHardwareMap(hw.reduce((acc: any, h: any) => ({ ...acc, [h.id]: h.name }), {}));
      }
    } catch (error) {
      console.error("Erro ao buscar dependências", error);
    }
  };

  const fetchBenchmarks = async () => {
    try {
      const data = await fetchAPI("/benchmarks/benchmarks/");
      setBenchmarks(data);

      // Dispara fetch de progresso para quem estiver rodando
      data.forEach(async (bench: any) => {
        if (bench.status === "RUNNING") {
          try {
            const progData = await fetchAPI(`/benchmarks/benchmarks/${bench.id}/progresso/`);
            const percentage = progData?.total ? Math.round((progData.completed / progData.total) * 100) : 0;
            setProgressMap(prev => ({ ...prev, [bench.id]: percentage }));
          } catch (e) {
            console.error(`Erro ao buscar progresso do benchmark ${bench.id}`);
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
    const interval = setInterval(fetchBenchmarks, 5000);
    return () => clearInterval(interval);
  }, []);

  return (
    <TooltipProvider delayDuration={300}>
      <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="p-6 md:p-12 max-w-6xl mx-auto space-y-8">

        <header className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
              <Activity className="h-8 w-8 text-primary" />
              Benchmarks
            </h1>
            <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono">
              /sys/tasks/benchmarks/list
            </p>
          </div>

          <div className="flex items-center gap-2">
            <div className="flex border-2 border-border rounded-sm bg-card p-1">
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button variant={viewMode === "list" ? "secondary" : "ghost"} size="icon" onClick={() => setViewMode("list")} className="h-8 w-8 rounded-sm">
                    <List className="h-4 w-4" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="bottom" className="font-mono text-[10px] uppercase">List View</TooltipContent>
              </Tooltip>
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button variant={viewMode === "grid" ? "secondary" : "ghost"} size="icon" onClick={() => setViewMode("grid")} className="h-8 w-8 rounded-sm">
                    <LayoutGrid className="h-4 w-4" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="bottom" className="font-mono text-[10px] uppercase">Grid View</TooltipContent>
              </Tooltip>
            </div>

            <div className="w-px h-6 bg-border mx-2" />

            <Link href="/benchmarks/novo">
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button variant="outline" size="icon" className="border-2 border-border rounded-sm hover:bg-primary hover:text-primary-foreground hover:border-primary transition-all">
                    <Plus className="h-4 w-4" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="bottom" className="font-mono text-[10px] uppercase">New Benchmark</TooltipContent>
              </Tooltip>
            </Link>
          </div>
        </header>

        {isLoading ? (
          <div className="flex justify-center p-12"><Loader2 className="h-8 w-8 animate-spin text-primary" /></div>
        ) : (
          <motion.div layout className={`grid gap-4 ${viewMode === "grid" ? "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3" : "grid-cols-1"}`}>
            <AnimatePresence>
              {benchmarks.map((bench) => {
                const isRunning = bench.status === "RUNNING";
                const isFailed = bench.status === "FAILED" || bench.status === "CANCELLED";
                const progress = progressMap[bench.id] || 0;

                const modelName = bench.slm_models?.[0] ? modelsMap[bench.slm_models[0]] || "Desconhecido" : "Nenhum";
                const hwName = bench.hardware_profiles?.[0] ? hardwareMap[bench.hardware_profiles[0]] || "Desconhecido" : "Nenhum";

                return (
                  <Link href={`/benchmarks/${bench.id}`} key={bench.id}>
                    <motion.div
                      layout initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} whileHover={{ y: -4 }}
                      className="group relative h-32 border-2 border-border rounded-sm bg-card overflow-hidden shadow-sm flex flex-col justify-center items-center transition-all hover:border-primary/50 cursor-pointer"
                    >
                      <div className="absolute inset-0 opacity-[0.02] pointer-events-none" style={{ backgroundImage: "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)", backgroundSize: "8px 8px" }} />

                      <div className="absolute inset-0 flex flex-col items-center justify-center transition-opacity duration-300 group-hover:opacity-0 group-hover:pointer-events-none">
                        {isRunning ? <Loader2 className="h-10 w-10 text-primary animate-spin mb-2" /> : isFailed ? <AlertCircle className="h-10 w-10 text-destructive mb-2" /> : <CheckCircle2 className="h-10 w-10 text-muted-foreground mb-2" />}
                        <span className="font-mono text-xs font-bold uppercase tracking-wider truncate px-4">{bench.name}</span>
                      </div>

                      <div className="absolute inset-0 p-4 flex flex-col justify-between opacity-0 transition-opacity duration-300 group-hover:opacity-100 bg-card/95 backdrop-blur-sm">
                        <div className="flex justify-between items-start w-full">
                          <span className="font-mono text-xs font-bold uppercase truncate text-primary">{bench.name}</span>
                          <ArrowRight className="h-4 w-4 text-muted-foreground opacity-50 shrink-0" />
                        </div>

                        <div className="space-y-3 w-full">
                          {isRunning ? (
                            <>
                              <div className="flex justify-between items-center text-[10px] font-mono uppercase text-muted-foreground">
                                <span>Running...</span>
                                <span>{progress}%</span>
                              </div>
                              <div className="w-full h-1.5 bg-muted rounded-full overflow-hidden border border-border">
                                <div className="h-full bg-primary" style={{ width: `${progress}%` }} />
                              </div>
                            </>
                          ) : (
                            <div className="flex flex-col gap-1.5 pt-2 border-t border-border/50">
                               <div className="flex items-center gap-2 text-xs font-mono text-muted-foreground truncate">
                                 <BrainCircuit className="h-3 w-3 text-primary shrink-0" /> {modelName}
                               </div>
                               <div className="flex items-center gap-2 text-xs font-mono text-muted-foreground truncate">
                                 <Server className="h-3 w-3 text-primary shrink-0" /> {hwName}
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
