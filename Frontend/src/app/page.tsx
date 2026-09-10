"use client";

import Link from "next/link";
import { useRef, useState, useEffect } from "react";
import {
  motion,
  useMotionValue,
  useSpring,
  useTransform,
  animate,
  type Variants,
} from "framer-motion";
import {
  ArrowRight,
  Cpu,
  Activity,
  Boxes,
  Layers,
  Trophy,
  ListChecks,
  PieChart,
  Gauge,
} from "lucide-react";
import { InteractiveSoc } from "@/components/iso-model";
import { Button } from "@/components/ui/button";
import {
  dashboardService,
  DashboardMetrics,
  StatusBreakdown,
  formatTokens,
} from "@/lib/services/dashboard-service";

// Metadados visuais por status de execução. As cores referenciam variáveis
// CSS da paleta (tons quentes/terrosos), adaptando-se a light/dark.
const STATUS_META: Record<string, { label: string; color: string }> = {
  COMPLETED: { label: "Concluído", color: "var(--status-completed)" },
  RUNNING: { label: "Em execução", color: "var(--status-running)" },
  FAILED: { label: "Falha", color: "var(--status-failed)" },
  PENDING: { label: "Pendente", color: "var(--status-pending)" },
  CANCELLED: { label: "Cancelado", color: "var(--status-cancelled)" },
  TIMEOUT: { label: "Timeout", color: "var(--status-timeout)" },
  SKIPPED: { label: "Pulada", color: "var(--status-skipped)" },
};

function statusMeta(status: string) {
  return STATUS_META[status] ?? { label: status, color: "var(--status-skipped)" };
}

function formatShortDate(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("pt-BR", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return "—";
  }
}

// Entrada escalonada e suave dos blocos/cards.
const containerVariants: Variants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.08, delayChildren: 0.05 },
  },
};

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 16 },
  show: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.5, ease: [0.22, 1, 0.36, 1] },
  },
};

// Número com contagem animada (0 → valor) ao carregar/atualizar.
function CountUp({
  value,
  format,
  decimals = 0,
  duration = 0.9,
}: {
  value: number;
  format?: (n: number) => string;
  decimals?: number;
  duration?: number;
}) {
  const [display, setDisplay] = useState(0);
  const prev = useRef(0);

  useEffect(() => {
    const controls = animate(prev.current, value, {
      duration,
      ease: [0.22, 1, 0.36, 1],
      onUpdate: (v) => setDisplay(v),
    });
    prev.current = value;
    return () => controls.stop();
  }, [value, duration]);

  if (format) return <>{format(display)}</>;
  return (
    <>
      {decimals > 0
        ? display.toFixed(decimals)
        : Math.round(display).toLocaleString("pt-BR")}
    </>
  );
}

// Donut de status em SVG — cada fatia "preenche" progressivamente de 0 até
// sua proporção, com pequeno atraso em cadeia.
function StatusDonut({
  segments,
  total,
  successRate,
}: {
  segments: StatusBreakdown[];
  total: number;
  successRate: number;
}) {
  // Prefixo acumulado (sem mutação) para posicionar cada fatia.
  const toPercent = (count: number) => (total > 0 ? (count / total) * 100 : 0);
  const arcs = segments.map((seg, i) => ({
    seg,
    percent: toPercent(seg.count),
    rotation:
      (segments.slice(0, i).reduce((sum, s) => sum + toPercent(s.count), 0) / 100) *
      360,
  }));

  return (
    <div className="relative h-28 w-28">
      <svg viewBox="0 0 36 36" className="h-full w-full -rotate-90">
        <circle
          cx="18"
          cy="18"
          r="15.915"
          fill="none"
          stroke="var(--secondary)"
          strokeWidth="3.5"
        />
        {arcs.map(({ seg, percent, rotation }, i) => (
          <motion.circle
            key={seg.status}
            cx="18"
            cy="18"
            r="15.915"
            fill="none"
            stroke={statusMeta(seg.status).color}
            strokeWidth="3.5"
            initial={{ strokeDasharray: "0 100" }}
            animate={{ strokeDasharray: `${percent} ${100 - percent}` }}
            transition={{ duration: 0.7, ease: "easeOut", delay: 0.2 + i * 0.12 }}
            style={{ transformOrigin: "center", rotate: rotation }}
          />
        ))}
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-mono text-2xl font-light tabular-nums">
          <CountUp value={successRate} format={(v) => `${Math.round(v)}%`} />
        </span>
        <span className="font-mono text-[9px] uppercase tracking-[0.15em] text-muted-foreground">
          sucesso
        </span>
      </div>
    </div>
  );
}

function FloatTag({
  label,
  value,
  className,
  x,
  y,
}: {
  label: string;
  value: React.ReactNode;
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
      <p className="text-sm font-semibold tracking-tight tabular-nums">{value}</p>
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
      value: metrics.downloadedModels,
      icon: Boxes,
    },
    {
      k: "Benchmarks Executados",
      value: metrics.completedBenchmarks,
      icon: Activity,
    },
    {
      k: "Perfis Definidos",
      value: metrics.hardwareProfilesCount,
      icon: Cpu,
    },
    {
      k: "Tokens Processados",
      value: metrics.totalTokensProcessed,
      icon: Layers,
      format: formatTokens,
    },
  ];

  // Derivados dos widgets 1–3.
  const totalExecutions = metrics.totalExecutions;
  const completedCount =
    metrics.statusBreakdown.find((s) => s.status === "COMPLETED")?.count ?? 0;
  const successRate =
    totalExecutions > 0 ? Math.round((completedCount / totalExecutions) * 100) : 0;
  const maxTps = metrics.modelTpsRanking[0]?.averageTps ?? 0;

  return (
    <motion.div
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.4 }}
      className="mx-auto flex max-w-6xl flex-col px-6 py-3 md:px-12 md:py-5"
    >
      <div
        ref={stageRef}
        onMouseMove={onMove}
        onMouseLeave={() => {
          mx.set(0);
          my.set(0);
        }}
        className="grid items-center gap-8 lg:grid-cols-[1.1fr_0.9fr]"
      >
        <div className="space-y-4">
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

        <div className="relative min-h-[160px]">
          <motion.div style={{ rotateX, rotateY }} className="h-full">
            <InteractiveSoc rotateX={0} rotateY={0} />
          </motion.div>
          <FloatTag
            label="Tokens/s"
            value={
              metrics.averageTps ? <CountUp value={metrics.averageTps} decimals={1} /> : "—"
            }
            className="left-[8%] top-[18%]"
            x={parallaxFarX}
            y={parallaxFarY}
          />
          <FloatTag
            label="TTFT"
            value={
              metrics.averageTtft ? (
                <CountUp value={metrics.averageTtft} format={(v) => `${v.toFixed(2)}s`} />
              ) : (
                "—"
              )
            }
            className="right-[6%] top-[28%]"
            x={parallaxNearX}
            y={parallaxNearY}
          />
          <FloatTag
            label="RAM pico"
            value={
              metrics.peakRamGb ? (
                <CountUp value={metrics.peakRamGb} format={(v) => `${v.toFixed(1)}GB`} />
              ) : (
                "—"
              )
            }
            className="bottom-[16%] left-[18%]"
            x={parallaxFarX}
            y={parallaxNearY}
          />
        </div>
      </div>

      <motion.div
        variants={containerVariants}
        initial="hidden"
        animate="show"
        className="mt-6 grid grid-cols-2 gap-px border border-border bg-border md:grid-cols-4"
      >
        {statCards.map((item) => (
          <motion.div variants={itemVariants} key={item.k} className="bg-background px-5 py-4">
            <p className="font-mono text-[10px] uppercase tracking-[0.2em] text-muted-foreground">
              {item.k}
            </p>
            <p className="mt-1 font-mono text-2xl font-light tracking-tight tabular-nums">
              <CountUp value={item.value} format={item.format} />
            </p>
          </motion.div>
        ))}
      </motion.div>

      {/* Widgets lado a lado: Últimas execuções | Ranking | Status */}
      <motion.div
        variants={containerVariants}
        initial="hidden"
        animate="show"
        className="mt-8 grid items-start gap-6 lg:grid-cols-[1.3fr_1fr_0.75fr]"
      >
        {/* Widget 1 — Últimas execuções */}
        <motion.div variants={itemVariants} className="border border-border bg-card">
          <div className="flex items-center gap-2 border-b border-border bg-muted/40 px-5 py-3">
            <ListChecks className="h-4 w-4 text-primary" />
            <h2 className="font-mono text-[11px] font-bold uppercase tracking-[0.18em]">
              Últimas execuções
            </h2>
            <Link
              href="/resultados"
              aria-label="Ver resultados"
              className="ml-auto text-muted-foreground transition-colors hover:text-primary"
            >
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
          {metrics.recentExecutions.length === 0 ? (
            <p className="py-8 text-center font-mono text-xs text-muted-foreground">
              Nenhuma execução recente.
            </p>
          ) : (
            <ul className="divide-y divide-border/60">
              {metrics.recentExecutions.map((exec) => {
                const meta = statusMeta(exec.status);
                return (
                  <li
                    key={exec.id}
                    className="flex items-start justify-between gap-3 px-5 py-3 font-mono"
                  >
                    {/* Esquerda: modelo · tempo · hardware */}
                    <div className="flex min-w-0 flex-1 items-center gap-2 text-xs">
                      <span
                        className="h-2 w-2 shrink-0 rounded-full"
                        style={{ backgroundColor: meta.color }}
                        title={meta.label}
                      />
                      <span className="truncate font-semibold text-foreground">
                        {exec.modelName}
                      </span>
                      <span className="flex shrink-0 items-center gap-1 text-muted-foreground">
                        <Gauge className="h-3 w-3" />
                        {exec.responseTime !== null
                          ? `${exec.responseTime.toFixed(2)}s`
                          : "—"}
                      </span>
                      {exec.hardwareProfileName && (
                        <span className="flex min-w-0 items-center gap-1 text-muted-foreground">
                          <Cpu className="h-3 w-3 shrink-0" />
                          <span className="truncate">{exec.hardwareProfileName}</span>
                        </span>
                      )}
                    </div>
                    {/* Direita: status e, abaixo, a data */}
                    <div className="flex shrink-0 flex-col items-end gap-1">
                      <span
                        className="text-[10px] uppercase tracking-wider"
                        style={{ color: meta.color }}
                      >
                        {meta.label}
                      </span>
                      <span className="text-[10px] text-muted-foreground">
                        {formatShortDate(exec.createdAt)}
                      </span>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </motion.div>

        {/* Widget 3 — Ranking de modelos por throughput */}
        <motion.div variants={itemVariants} className="border border-border bg-card">
          <div className="flex items-center gap-2 border-b border-border bg-muted/40 px-5 py-3">
            <Trophy className="h-4 w-4 text-primary" />
            <h2 className="font-mono text-[11px] font-bold uppercase tracking-[0.18em]">
              Ranking de throughput
            </h2>
            <span className="ml-auto font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
              tok/s
            </span>
          </div>
          <div className="p-5">
            {metrics.modelTpsRanking.length === 0 ? (
              <p className="py-8 text-center font-mono text-xs text-muted-foreground">
                Sem execuções com throughput medido ainda.
              </p>
            ) : (
              <ul className="space-y-4">
                {metrics.modelTpsRanking.map((m, i) => (
                  <li key={m.modelName} className="flex items-center gap-3">
                    <span className="w-4 shrink-0 font-mono text-xs font-bold text-muted-foreground">
                      {i + 1}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="mb-1 flex items-baseline justify-between gap-2">
                        <span className="truncate font-mono text-xs font-semibold text-foreground">
                          {m.modelName}
                        </span>
                        <span className="shrink-0 font-mono text-sm font-light tabular-nums">
                          <CountUp value={m.averageTps} decimals={1} />
                          <span className="ml-1 text-[10px] text-muted-foreground">
                            ({m.executions})
                          </span>
                        </span>
                      </div>
                      <div className="h-1.5 w-full overflow-hidden rounded-full bg-secondary">
                        <motion.div
                          className="h-full rounded-full bg-primary"
                          initial={{ width: 0 }}
                          animate={{
                            width: `${maxTps > 0 ? (m.averageTps / maxTps) * 100 : 0}%`,
                          }}
                          transition={{
                            duration: 0.8,
                            ease: "easeOut",
                            delay: 0.15 + i * 0.1,
                          }}
                        />
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </motion.div>

        {/* Widget 2 — Taxa de sucesso / distribuição por status */}
        <motion.div variants={itemVariants} className="border border-border bg-card">
          <div className="flex items-center gap-2 border-b border-border bg-muted/40 px-5 py-3">
            <PieChart className="h-4 w-4 text-primary" />
            <h2 className="font-mono text-[11px] font-bold uppercase tracking-[0.18em]">
              Status das execuções
            </h2>
          </div>
          <div className="p-5">
            {totalExecutions === 0 ? (
              <p className="py-8 text-center font-mono text-xs text-muted-foreground">
                Nenhuma execução registrada.
              </p>
            ) : (
              <div className="flex flex-col items-center gap-5">
                <StatusDonut
                  segments={metrics.statusBreakdown}
                  total={totalExecutions}
                  successRate={successRate}
                />
                <ul className="w-full space-y-1.5">
                  {metrics.statusBreakdown.map((seg) => (
                    <li
                      key={seg.status}
                      className="flex items-center gap-2 font-mono text-[11px]"
                    >
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-[2px]"
                        style={{ backgroundColor: statusMeta(seg.status).color }}
                      />
                      <span className="text-muted-foreground">
                        {statusMeta(seg.status).label}
                      </span>
                      <span className="ml-auto tabular-nums font-semibold text-foreground">
                        <CountUp value={seg.count} />
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </motion.div>
      </motion.div>
    </motion.div>
  );
}
