"use client";

import Link from "next/link";
import { useRef, useState, useEffect } from "react";
import { motion, useMotionValue, useSpring, useTransform } from "framer-motion";
import { ArrowRight, Cpu, Activity, Boxes, Layers } from "lucide-react";
import { InteractiveSoc } from "@/components/iso-model";
import { Button } from "@/components/ui/button";
import { dashboardService, DashboardMetrics } from "@/lib/services/dashboard-service";

function FloatTag({
  label,
  value,
  className,
  x,
  y,
}: {
  label: string;
  value: string;
  className: string;
  x: ReturnType<typeof useSpring>;
  y: ReturnType<typeof useSpring>;
}) {
  return (
    <motion.div
      style={{ x, y }}
      className={`absolute rounded-sm border border-border bg-card/90 px-3 py-1.5 font-mono shadow-sm backdrop-blur-sm ${className}`}
    >
      <p className="text-[9px] uppercase tracking-[0.2em] text-muted-foreground">{label}</p>
      <p className="text-sm font-semibold tracking-tight">{value}</p>
    </motion.div>
  );
}

export default function Home() {
  const [metrics, setMetrics] = useState<DashboardMetrics>(dashboardService.getDefaultMetrics());
  const stageRef = useRef<HTMLDivElement>(null);
  const mx = useMotionValue(0);
  const my = useMotionValue(0);
  const sx = useSpring(mx, { stiffness: 120, damping: 18 });
  const sy = useSpring(my, { stiffness: 120, damping: 18 });
  const rotateY = useTransform(sx, [-0.5, 0.5], [-16, 16]);
  const rotateX = useTransform(sy, [-0.5, 0.5], [12, -12]);
  const parallaxFarX = useTransform(sx, [-0.5, 0.5], [14, -14]);
  const parallaxFarY = useTransform(sy, [-0.5, 0.5], [10, -10]);
  const parallaxNearX = useTransform(sx, [-0.5, 0.5], [-18, 18]);
  const parallaxNearY = useTransform(sy, [-0.5, 0.5], [-12, 12]);

  useEffect(() => {
    let isMounted = true;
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

  const onMove = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = stageRef.current?.getBoundingClientRect();
    if (!rect) return;
    mx.set((e.clientX - rect.left) / rect.width - 0.5);
    my.set((e.clientY - rect.top) / rect.height - 0.5);
  };

  const statCards = [
    {
      k: "Modelos Baixados",
      v: metrics.isLoading ? "—" : String(metrics.downloadedModels),
      icon: Boxes,
    },
    {
      k: "Benchmarks Executados",
      v: metrics.isLoading ? "—" : String(metrics.completedBenchmarks),
      icon: Activity,
    },
    {
      k: "Perfis Definidos",
      v: metrics.isLoading ? "—" : String(metrics.hardwareProfilesCount),
      icon: Cpu,
    },
    {
      k: "Tokens Processados",
      v: metrics.isLoading ? "—" : metrics.formattedTokens,
      icon: Layers,
    },
  ];

  const tpsFormatted = metrics.averageTps ? metrics.averageTps.toFixed(1) : "—";
  const ttftFormatted = metrics.averageTtft ? `${metrics.averageTtft.toFixed(2)}s` : "—";
  const ramFormatted = metrics.peakRamGb ? `${metrics.peakRamGb.toFixed(1)}GB` : "—";

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-6xl flex-col px-6 py-10 md:px-12 md:py-16"
    >
      <div
        ref={stageRef}
        onMouseMove={onMove}
        onMouseLeave={() => {
          mx.set(0);
          my.set(0);
        }}
        className="grid flex-1 items-center gap-10 lg:grid-cols-[1.1fr_0.9fr]"
      >
        <div className="space-y-6">
          <p className="font-mono text-[10px] uppercase tracking-[0.28em] text-primary">
            {metrics.isLoading
              ? "Carregando telemetria..."
              : `Status · ${metrics.hardwareProfilesCount} perfis ativos`}
          </p>
          <h1 className="max-w-xl text-3xl font-semibold tracking-tight sm:text-4xl">
            EDGE COMPUTING LLM
          </h1>
          <p className="max-w-md font-mono text-[11px] font-light uppercase leading-6 tracking-[0.14em] text-muted-foreground">
            Simulação de computação em borda para comparação de TTFT, throughput e memória em SLMs e VLMs.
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

        <div className="relative min-h-[320px]">
          <motion.div style={{ rotateX, rotateY }} className="h-full">
            <InteractiveSoc rotateX={0} rotateY={0} />
          </motion.div>
          <FloatTag
            label="Tokens/s"
            value={tpsFormatted}
            className="left-[8%] top-[18%]"
            x={parallaxFarX}
            y={parallaxFarY}
          />
          <FloatTag
            label="TTFT"
            value={ttftFormatted}
            className="right-[6%] top-[28%]"
            x={parallaxNearX}
            y={parallaxNearY}
          />
          <FloatTag
            label="RAM pico"
            value={ramFormatted}
            className="bottom-[16%] left-[18%]"
            x={parallaxFarX}
            y={parallaxNearY}
          />
        </div>
      </div>

      <div className="mt-10 grid grid-cols-2 gap-px border border-border bg-border md:grid-cols-4">
        {statCards.map((item) => (
          <div key={item.k} className="bg-background px-5 py-4">
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
              {item.k}
            </p>
            <p className="mt-1 font-mono text-2xl font-light tracking-tight">{item.v}</p>
          </div>
        ))}
      </div>
    </motion.div>
  );
}
