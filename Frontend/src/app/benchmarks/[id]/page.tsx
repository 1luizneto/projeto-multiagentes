"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Activity, Trash2, Cpu, BrainCircuit, Target, CheckCircle2, BarChart, Loader2 } from "lucide-react";
import { motion } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { fetchAPI } from "@/lib/api"; // <-- Ajuste o caminho

export default function BenchmarkDetailsPage({ params }: { params: { id: string } }) {
  const router = useRouter();

  const [config, setConfig] = useState<any>(null);
  const [modelsMap, setModelsMap] = useState<Record<string, string>>({});
  const [hardwareMap, setHardwareMap] = useState<Record<string, string>>({});

  const [resultados, setResultados] = useState<any>(null);
  const [progresso, setProgresso] = useState<any>(null);

  const [isLoading, setIsLoading] = useState(true);

  const loadDependencies = async () => {
    try {
      const [models, hw] = await Promise.all([
        fetchAPI("/benchmarks/modelos/"),
        fetchAPI("/hardware-profiles/")
      ]);
      if (models) {
        setModelsMap(models.reduce((acc: any, i: any) => ({ ...acc, [i.id]: i.name }), {}));
      }
      if (hw) {
        setHardwareMap(hw.reduce((acc: any, i: any) => ({ ...acc, [i.id]: i.name }), {}));
      }
    } catch (e) {
      console.error(e);
    }
  };

  const loadData = async () => {
    try {
      const configData = await fetchAPI(`/benchmarks/benchmarks/${params.id}/`);
      setConfig(configData);

      if (configData.status === "COMPLETED") {
        try {
          const res = await fetchAPI(`/benchmarks/benchmarks/${params.id}/resultados/`);
          if (res) setResultados(res);
        } catch (e) {
          console.error("Resultados ainda indisponíveis", e);
        }
      } else if (configData.status === "RUNNING") {
        try {
          const prog = await fetchAPI(`/benchmarks/benchmarks/${params.id}/progresso/`);
          if (prog) setProgresso(prog);
        } catch (e) {
          console.error("Progresso indisponível", e);
        }
      }
    } catch (error) {
      console.error(error);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadDependencies().then(() => loadData());
    const interval = setInterval(() => {
      if (config && config.status === "RUNNING") loadData();
    }, 5000);
    return () => clearInterval(interval);
  }, [params.id, config?.status]);

  const handleDelete = async () => {
    if (!confirm("Tem certeza que deseja apagar?")) return;
    try {
      await fetchAPI(`/benchmarks/benchmarks/${params.id}/`, { method: "DELETE" });
      router.push("/benchmarks");
    } catch (error) {
      alert("Erro ao excluir.");
    }
  };

  if (isLoading) return <div className="min-h-screen flex items-center justify-center"><Loader2 className="h-8 w-8 text-primary animate-spin" /></div>;
  if (!config) return <div className="text-center p-12 font-mono">Benchmark não encontrado.</div>;

  const isCompleted = config.status === "COMPLETED";
  const modelName = config.slm_models?.[0] ? modelsMap[config.slm_models[0]] || "Desconhecido" : "Nenhum";
  const hwName = config.hardware_profiles?.[0] ? hardwareMap[config.hardware_profiles[0]] || "Desconhecido" : "Nenhum";
  const currentProgressPct = progresso?.total ? Math.round((progresso.completed / progresso.total) * 100) : 0;

  return (
    <TooltipProvider delayDuration={300}>
      <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} className="p-6 md:p-12 max-w-5xl mx-auto space-y-6">

        <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-6">
          <div>
            <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
              <BarChart className="h-8 w-8 text-primary" /> Resultados
            </h1>
            <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono flex items-center gap-2">
              /sys/tasks/benchmarks/{params.id.slice(0, 8)}
              {isCompleted ? (
                <span className="flex items-center gap-1 text-[10px] bg-green-500/10 text-green-500 px-2 py-0.5 rounded-sm border border-green-500/20"><CheckCircle2 className="h-3 w-3"/> DONE</span>
              ) : (
                <span className="flex items-center gap-1 text-[10px] bg-primary/10 text-primary px-2 py-0.5 rounded-sm border border-primary/20"><Activity className="h-3 w-3 animate-pulse"/> {config.status}</span>
              )}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Tooltip>
              <TooltipTrigger asChild>
                <Button onClick={handleDelete} variant="outline" size="icon" className="rounded-sm border-2 border-destructive/50 text-destructive hover:bg-destructive hover:text-destructive-foreground transition-colors">
                  <Trash2 className="h-4 w-4" />
                </Button>
              </TooltipTrigger>
              <TooltipContent side="bottom" className="font-mono text-[10px] uppercase">Deletar Benchmark</TooltipContent>
            </Tooltip>
            <div className="w-px h-6 bg-border mx-1" />
            <Link href="/benchmarks">
              <Button variant="outline" size="icon" className="rounded-sm border-2 border-border shadow-sm hover:bg-secondary">
                <ArrowLeft className="h-4 w-4" />
              </Button>
            </Link>
          </div>
        </header>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <motion.div initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 }} className="lg:col-span-1 border-2 border-border rounded-sm bg-card overflow-hidden shadow-sm flex flex-col">
            <div className="h-8 border-b-2 border-border bg-muted/50 flex items-center justify-between px-4">
              <span className="text-[10px] font-mono font-bold uppercase tracking-widest text-muted-foreground">sys.config</span>
            </div>
            <div className="p-6 space-y-6 font-mono text-sm">
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground uppercase flex items-center gap-1"><Target className="h-3 w-3"/> Nome</span>
                <p className="font-bold">{config.name}</p>
              </div>
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground uppercase flex items-center gap-1"><BrainCircuit className="h-3 w-3"/> Modelos SLM</span>
                <div className="flex flex-wrap gap-2 pt-1">
                  <span className="bg-secondary px-2 py-1 border-2 border-border text-xs rounded-sm">{modelName}</span>
                </div>
              </div>
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground uppercase flex items-center gap-1"><Cpu className="h-3 w-3"/> Hardware Profile</span>
                <div className="flex flex-wrap gap-2 pt-1">
                  <span className="bg-secondary px-2 py-1 border-2 border-border text-xs rounded-sm">{hwName}</span>
                </div>
              </div>
              {config.generation_parameters && (
                <div className="space-y-1 pt-4 border-t-2 border-border/50">
                  <span className="text-[10px] text-muted-foreground uppercase">Gen Params</span>
                  <pre className="text-xs text-muted-foreground bg-background p-2 border border-border rounded-sm mt-2 whitespace-pre-wrap">
                    {JSON.stringify(config.generation_parameters, null, 2)}
                  </pre>
                </div>
              )}
            </div>
          </motion.div>

          <motion.div initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.2 }} className="lg:col-span-2 border-2 border-border rounded-sm bg-card overflow-hidden shadow-sm flex flex-col relative min-h-[300px]">
             <div className="h-8 border-b-2 border-border bg-muted/50 flex items-center justify-between px-4">
              <span className="text-[10px] font-mono font-bold uppercase tracking-widest text-muted-foreground">
                {isCompleted ? "aggregated_results.out" : "execution_progress.out"}
              </span>
              <div className="flex gap-1.5">
                <div className="w-1.5 h-1.5 rounded-full bg-border" />
                <div className="w-1.5 h-1.5 rounded-full bg-border" />
                <div className={`w-1.5 h-1.5 rounded-full ${!isCompleted ? "bg-primary/80 animate-pulse" : "bg-border"}`} />
              </div>
            </div>

            <div className="absolute inset-0 opacity-[0.02] pointer-events-none mt-8" style={{ backgroundImage: "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)", backgroundSize: "16px 16px" }} />

            <div className="p-8 relative z-10 h-full flex flex-col justify-center">

              {!isCompleted && (
                 <div className="space-y-6 max-w-md mx-auto w-full">
                 <div className="text-center space-y-2">
                   <Activity className="h-10 w-10 text-primary mx-auto animate-pulse" />
                   <p className="font-mono text-sm uppercase text-muted-foreground">Executando Testes...</p>
                 </div>
                 <div className="space-y-2">
                   <div className="flex justify-between font-mono text-[10px] uppercase text-muted-foreground">
                     <span>Progresso Total</span>
                     <span>{currentProgressPct}%</span>
                   </div>
                   <div className="w-full h-2 bg-muted rounded-full overflow-hidden border border-border">
                      <div className="h-full bg-primary transition-all duration-500 ease-in-out" style={{ width: `${currentProgressPct}%` }} />
                   </div>
                 </div>
              </div>
              )}

              {isCompleted && resultados && (
                <div className="grid grid-cols-2 gap-8">
                  <div className="p-6 border-2 border-border rounded-sm bg-background/50 space-y-2 flex flex-col justify-center">
                    <span className="font-mono text-[10px] uppercase text-muted-foreground font-bold tracking-widest">Avg Latency</span>
                    <p className="text-3xl font-bold font-mono">
                      {resultados.avg_latency ? resultados.avg_latency.toFixed(2) : "0.00"}
                      <span className="text-sm text-primary ml-1">s/token</span>
                    </p>
                  </div>
                  <div className="p-6 border-2 border-border rounded-sm bg-background/50 space-y-2 flex flex-col justify-center">
                    <span className="font-mono text-[10px] uppercase text-muted-foreground font-bold tracking-widest">Throughput</span>
                    <p className="text-3xl font-bold font-mono">
                      {resultados.throughput ? resultados.throughput.toFixed(2) : "0.00"}
                      <span className="text-sm text-primary ml-1">t/s</span>
                    </p>
                  </div>
                  <div className="p-6 border-2 border-border rounded-sm bg-background/50 space-y-2 flex flex-col justify-center col-span-2">
                    <span className="font-mono text-[10px] uppercase text-muted-foreground font-bold tracking-widest flex justify-between">
                      <span>Taxa de Sucesso (Execuções)</span>
                      <span className="text-primary">{resultados.success_rate || 100}%</span>
                    </span>
                    <div className="w-full h-3 bg-muted rounded-sm border-2 border-border mt-3 overflow-hidden">
                      <div className="h-full bg-green-500/80 transition-all duration-500" style={{ width: `${resultados.success_rate || 100}%` }} />
                    </div>
                  </div>
                </div>
              )}

            </div>
          </motion.div>
        </div>
      </motion.div>
    </TooltipProvider>
  );
}
