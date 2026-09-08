"use client";

import Link from "next/link";
import { useState, useEffect } from "react";
import { motion } from "framer-motion";
import { ArrowRight, Cpu, Activity, Layers, Boxes } from "lucide-react";
import { RetroWorkstation } from "@/components/retro-workstation";
import { dashboardService, DashboardMetrics } from "@/lib/services/dashboard-service";
import { Button } from "@/components/ui/button";

export default function Home() {
  const [metrics, setMetrics] = useState<DashboardMetrics>(dashboardService.getDefaultMetrics());

  useEffect(() => {
    let isMounted = true;
    setMetrics((prev) => ({ ...prev, isLoading: true }));
    dashboardService
      .getMetrics()
      .then((data) => {
        if (isMounted) {
          setMetrics(data);
        }
      })
      .catch(() => {
        if (isMounted) {
          setMetrics((prev) => ({ ...prev, isLoading: false }));
        }
      });

    return () => {
      isMounted = false;
    };
  }, []);

  const statCards = [
    {
      title: "Modelos Baixados",
      value: metrics.downloadedModels,
      subtext: `${metrics.totalModels} no catálogo local`,
      icon: Boxes,
    },
    {
      title: "Benchmarks",
      value: metrics.completedBenchmarks,
      subtext: `${metrics.totalBenchmarks} jobs configurados`,
      icon: Activity,
    },
    {
      title: "Perfis de Hardware",
      value: metrics.hardwareProfilesCount,
      subtext: "Matrizes edge ativas",
      icon: Cpu,
    },
    {
      title: "Tokens Processados",
      value: metrics.formattedTokens,
      subtext: "Volume inferido total",
      icon: Layers,
    },
  ];

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-6xl flex-col px-6 py-10 md:px-12 md:py-16"
    >
      <div className="grid flex-1 items-center gap-10 lg:grid-cols-[1.1fr_0.9fr]">
        <div className="space-y-6">
          <p className="font-mono text-[10px] uppercase tracking-[0.28em] text-primary">
            {metrics.isLoading
              ? "Sprint · Carregando telemetria..."
              : `Sprint · ${metrics.hardwareProfilesCount} perfis ativos`}
          </p>
          <h1 className="max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">
            BEM VINDO AO EDGE COMPUTING LLM
          </h1>
          <p className="max-w-md font-mono text-[11px] font-light uppercase leading-6 tracking-[0.14em] text-muted-foreground">
            Simule ambientes de computação em borda e compare TTFT, throughput e memória em SLMs e VLMs.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link href="/benchmarks/novo">
              <Button className="rounded-sm border-2 border-primary font-mono text-xs uppercase tracking-widest">
                Nova execução <ArrowRight className="ml-2 h-4 w-4" />
              </Button>
            </Link>
            <Link href="/hardware">
              <Button
                variant="outline"
                className="rounded-sm border-2 font-mono text-xs uppercase tracking-widest"
              >
                Ver perfis de hardware
              </Button>
            </Link>
          </div>
        </div>

        <div className="relative flex items-center justify-center">
          <RetroWorkstation metrics={metrics} />
        </div>
      </div>

      <div className="mt-10 grid grid-cols-2 gap-px border border-border bg-border md:grid-cols-4">
        {statCards.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.title} className="bg-background px-5 py-4 flex flex-col justify-between">
              <div className="flex items-center justify-between">
                <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
                  {item.title}
                </p>
                <Icon className="h-4 w-4 text-muted-foreground/60" />
              </div>
              <div className="mt-2">
                <p className="font-mono text-2xl font-light tracking-tight">
                  {metrics.isLoading ? "—" : item.value}
                </p>
                <p className="mt-1 font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
                  {item.subtext}
                </p>
              </div>
            </div>
          );
        })}
      </div>
    </motion.div>
  );
}
