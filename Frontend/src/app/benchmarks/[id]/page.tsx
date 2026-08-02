"use client";

import React from "react";
import Link from "next/link";
import {
  ArrowLeft, Activity, Trash2, Cpu, BrainCircuit, Target, CheckCircle2, BarChart
} from "lucide-react";
import { motion } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

export default function BenchmarkDetailsPage({ params }: { params: { id: string } }) {
  // Mock Data
  const isCompleted = true;

  return (
    <TooltipProvider delayDuration={300}>
      <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} className="p-6 md:p-12 max-w-5xl mx-auto space-y-6">

        {/* Cabeçalho */}
        <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-6">
          <div>
            <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
              <BarChart className="h-8 w-8 text-primary" />
              Resultados
            </h1>
            <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono flex items-center gap-2">
              /sys/tasks/benchmarks/{params.id.slice(0, 8)}
              {isCompleted ? (
                <span className="flex items-center gap-1 text-[10px] bg-green-500/10 text-green-500 px-2 py-0.5 rounded-sm border border-green-500/20"><CheckCircle2 className="h-3 w-3"/> DONE</span>
              ) : (
                <span className="flex items-center gap-1 text-[10px] bg-primary/10 text-primary px-2 py-0.5 rounded-sm border border-primary/20"><Activity className="h-3 w-3 animate-pulse"/> RUNNING</span>
              )}
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Tooltip>
              <TooltipTrigger asChild>
                <Button variant="outline" size="icon" className="rounded-sm border-2 border-destructive/50 text-destructive hover:bg-destructive hover:text-destructive-foreground transition-colors">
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

        {/* Janela de Resultados / Config (Retro UI) */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">

          {/* Painel Esquerdo: Configuração */}
          <motion.div initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.1 }} className="lg:col-span-1 border-2 border-border rounded-sm bg-card overflow-hidden shadow-sm flex flex-col">
            <div className="h-8 border-b-2 border-border bg-muted/50 flex items-center justify-between px-4">
              <span className="text-[10px] font-mono font-bold uppercase tracking-widest text-muted-foreground">sys.config</span>
            </div>
            <div className="p-6 space-y-6 font-mono text-sm">
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground uppercase flex items-center gap-1"><Target className="h-3 w-3"/> Nome</span>
                <p className="font-bold">LLaMA Stress Test</p>
              </div>
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground uppercase flex items-center gap-1"><BrainCircuit className="h-3 w-3"/> Modelos SLM</span>
                <div className="flex flex-wrap gap-2 pt-1">
                  <span className="bg-secondary px-2 py-1 border-2 border-border text-xs rounded-sm">llama-3-8b</span>
                </div>
              </div>
              <div className="space-y-1">
                <span className="text-[10px] text-muted-foreground uppercase flex items-center gap-1"><Cpu className="h-3 w-3"/> Hardware Profile</span>
                <div className="flex flex-wrap gap-2 pt-1">
                  <span className="bg-secondary px-2 py-1 border-2 border-border text-xs rounded-sm">RPi 5 (8GB)</span>
                </div>
              </div>
              <div className="space-y-1 pt-4 border-t-2 border-border/50">
                <span className="text-[10px] text-muted-foreground uppercase">Gen Params</span>
                <pre className="text-xs text-muted-foreground bg-background p-2 border border-border rounded-sm mt-2">
{`{
  "temp": 0.7,
  "top_k": 40,
  "ctx": 2048
}`}
                </pre>
              </div>
            </div>
          </motion.div>

          {/* Painel Direito: Resultados Agregados */}
          <motion.div initial={{ opacity: 0, x: 10 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: 0.2 }} className="lg:col-span-2 border-2 border-border rounded-sm bg-card overflow-hidden shadow-sm flex flex-col relative">
             <div className="h-8 border-b-2 border-border bg-muted/50 flex items-center justify-between px-4">
              <span className="text-[10px] font-mono font-bold uppercase tracking-widest text-muted-foreground">aggregated_results.out</span>
              <div className="flex gap-1.5">
                <div className="w-1.5 h-1.5 rounded-full bg-border" />
                <div className="w-1.5 h-1.5 rounded-full bg-border" />
                <div className="w-1.5 h-1.5 rounded-full bg-border" />
              </div>
            </div>

            <div className="absolute inset-0 opacity-[0.02] pointer-events-none mt-8" style={{ backgroundImage: "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)", backgroundSize: "16px 16px" }} />

            <div className="p-8 grid grid-cols-2 gap-8 relative z-10">
              {/* Mocking os resultados agregados da documentação */}
              <div className="p-6 border-2 border-border rounded-sm bg-background/50 space-y-2 flex flex-col justify-center">
                 <span className="font-mono text-[10px] uppercase text-muted-foreground font-bold tracking-widest">Avg Latency</span>
                 <p className="text-3xl font-bold font-mono">1.24<span className="text-sm text-primary ml-1">s/token</span></p>
              </div>
              <div className="p-6 border-2 border-border rounded-sm bg-background/50 space-y-2 flex flex-col justify-center">
                 <span className="font-mono text-[10px] uppercase text-muted-foreground font-bold tracking-widest">Throughput</span>
                 <p className="text-3xl font-bold font-mono">8.4<span className="text-sm text-primary ml-1">t/s</span></p>
              </div>
              <div className="p-6 border-2 border-border rounded-sm bg-background/50 space-y-2 flex flex-col justify-center col-span-2">
                 <span className="font-mono text-[10px] uppercase text-muted-foreground font-bold tracking-widest flex justify-between">
                   <span>Taxa de Sucesso (Execuções)</span>
                   <span className="text-primary">100 / 100</span>
                 </span>
                 <div className="w-full h-3 bg-muted rounded-sm border-2 border-border mt-3 overflow-hidden">
                   <div className="h-full bg-green-500/80 w-full" />
                 </div>
              </div>
            </div>
          </motion.div>
        </div>

      </motion.div>
    </TooltipProvider>
  );
}
