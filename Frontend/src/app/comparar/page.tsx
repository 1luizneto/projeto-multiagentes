"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  Scale,
  ArrowRight,
  Loader2,
  Ban,
  Trophy,
  Layers,
  HardDrive,
  Settings2,
  CheckCircle2,
  XCircle,
  Download,
  History,
  Trash2,
  Clock,
  ChevronDown,
  ChevronUp,
  X,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { toast } from "sonner";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { fetchAPI, APIError } from "@/lib/api";
import { usePersistentState } from "@/hooks/use-persistent-state";

// data-model.md "Comparação entre Benchmarks" —
// GET /benchmarks/benchmarks/comparar/?benchmark_a=&benchmark_b=
// (US-21, contracts/comparar-benchmarks.md). Só leitura; a tela nunca
// recalcula `favorable` nem nenhuma outra derivação (Princípio V).

type BenchmarkItem = { id: string; name: string; status: string };

type MetricPair<T = number> = { a: T | null; b: T | null; favorable?: "a" | "b" | null };

type ComparisonHistoryItem = {
  id: string;
  idA: string;
  nameA: string;
  idB: string;
  nameB: string;
  timestamp: string;
  identicalConfig?: boolean;
};

function formatDate(isoString: string): string {
  try {
    const d = new Date(isoString);
    return d.toLocaleString("pt-BR", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return isoString;
  }
}

type ComparePayload = {
  benchmark_a: { id: string; name: string };
  benchmark_b: { id: string; name: string };
  metrics: {
    performance: {
      has_sufficient_warm_samples: { a: boolean; b: boolean };
      latency_seconds_mean: MetricPair;
      latency_seconds_p95: MetricPair;
      throughput_tps_mean: MetricPair;
      success_rate: MetricPair;
      sample_size: { a: number; b: number };
    };
    resources: {
      available_a: boolean;
      available_b: boolean;
      peak_ram_mb: MetricPair;
      avg_cpu_percent: MetricPair;
      avg_cpu_freq_mhz: MetricPair;
      avg_temperature_celsius: MetricPair;
      throttling_suspected: { a: boolean; b: boolean };
    };
    quality: {
      available_a: boolean;
      available_b: boolean;
      avg_score: MetricPair;
    };
    disk: {
      models: { model_name: string; a: number | null; b: number | null }[];
    };
  };
  config_diff: {
    identical: boolean;
    differences: { aspect: string; a: unknown; b: unknown }[];
    models: { common: string[]; only_a: string[]; only_b: string[] };
    hardware_profiles: { common: string[]; only_a: string[]; only_b: string[] };
  };
};

function fmt(v: number | null | undefined, digits = 1, unit = ""): string {
  if (v === null || v === undefined) return "—";
  return `${v.toFixed(digits)}${unit ? ` ${unit}` : ""}`;
}

function formatBytes(bytes: number | null): string {
  if (bytes === null || bytes === undefined) return "—";
  return `${(bytes / 1e6).toFixed(0)} MB`;
}

// Descreve um lado (A/B) como "<modelos> em <perfis>", reconstruído do
// config_diff (comuns + exclusivos daquele lado).
function describeSide(cd: ComparePayload["config_diff"], side: "a" | "b"): string {
  const only = <T,>(o: { common: T[]; only_a: T[]; only_b: T[] }) =>
    [...o.common, ...(side === "a" ? o.only_a : o.only_b)];
  const models = only(cd.models).join(", ") || "—";
  const profiles = only(cd.hardware_profiles).join(", ") || "—";
  return `${models} em ${profiles}`;
}

// FR-004 (mesmo padrão de /resultados/[id]) — indisponível é explícito,
// nunca um zero/traço genérico indistinguível de dado real.
function Unavailable() {
  return (
    <span className="inline-flex items-center gap-1 text-muted-foreground/70">
      <Ban className="h-3 w-3" /> indisponível
    </span>
  );
}

function MetricRow({
  label,
  a,
  b,
  favorable,
  digits = 1,
  unit = "",
  available = true,
}: {
  label: string;
  a: number | null;
  b: number | null;
  favorable?: "a" | "b" | null;
  digits?: number;
  unit?: string;
  available?: boolean;
}) {
  return (
    <tr className="border-b border-border/50">
      <td className="px-4 py-2.5 text-muted-foreground">{label}</td>
      <td className={`px-4 py-2.5 font-mono ${favorable === "a" ? "font-bold text-emerald-600 dark:text-emerald-400" : "text-foreground"}`}>
        {!available ? <Unavailable /> : (
          <span className="inline-flex items-center gap-1.5">
            {favorable === "a" && <Trophy className="h-3 w-3 text-emerald-600 dark:text-emerald-400" />}
            {fmt(a, digits, unit)}
          </span>
        )}
      </td>
      <td className={`px-4 py-2.5 font-mono ${favorable === "b" ? "font-bold text-emerald-600 dark:text-emerald-400" : "text-foreground"}`}>
        {!available ? <Unavailable /> : (
          <span className="inline-flex items-center gap-1.5">
            {favorable === "b" && <Trophy className="h-3 w-3 text-emerald-600 dark:text-emerald-400" />}
            {fmt(b, digits, unit)}
          </span>
        )}
      </td>
    </tr>
  );
}

function BoolIcon({ v }: { v: boolean }) {
  return v ? (
    <XCircle className="h-3.5 w-3.5 text-destructive" />
  ) : (
    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
  );
}

function BoolRow({ label, a, b }: { label: string; a: boolean; b: boolean }) {
  return (
    <tr className="border-b border-border/50">
      <td className="px-4 py-2.5 text-muted-foreground">{label}</td>
      <td className="px-4 py-2.5">
        <BoolIcon v={a} />
      </td>
      <td className="px-4 py-2.5">
        <BoolIcon v={b} />
      </td>
    </tr>
  );
}

export default function CompararPage() {
  const [benchmarks, setBenchmarks] = useState<BenchmarkItem[]>([]);
  const [idA, setIdA] = useState<string>("");
  const [idB, setIdB] = useState<string>("");
  const [comparison, setComparison] = useState<ComparePayload | null>(null);
  const [isLoadingList, setIsLoadingList] = useState(true);
  const [isComparing, setIsComparing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);

  const [history, setHistory] = usePersistentState<ComparisonHistoryItem[]>("comparison:history", []);
  const [showHistory, setShowHistory] = useState<boolean>(true);

  const handleExportPdf = async () => {
    if (!comparison) return;
    setExporting(true);
    try {
      // import dinâmico: só carrega o jsPDF (e a matriz) ao exportar.
      const { exportComparisonPdf } = await import("@/lib/export/comparison-pdf");
      exportComparisonPdf(comparison);
    } catch (err) {
      console.error("Erro ao gerar PDF:", err);
      toast.error("Falha ao gerar o PDF.");
    } finally {
      setExporting(false);
    }
  };

  const loadFromHistory = (item: ComparisonHistoryItem) => {
    setIdA(item.idA);
    setIdB(item.idB);
    toast.success(`Comparação carregada: ${item.nameA} vs ${item.nameB}`);
  };

  const removeFromHistory = (id: string, e: React.MouseEvent) => {
    e.stopPropagation();
    setHistory((prev) => prev.filter((h) => h.id !== id));
    toast.info("Comparação removida do histórico.");
  };

  const clearHistory = () => {
    setHistory([]);
    toast.info("Histórico de comparações limpo.");
  };

  useEffect(() => {
    let mounted = true;
    fetchAPI("/benchmarks/benchmarks/")
      .then((data) => {
        if (mounted && Array.isArray(data)) setBenchmarks(data.filter((b: BenchmarkItem) => b.status === "COMPLETED"));
      })
      .catch((err) => console.error("Erro ao carregar benchmarks:", err))
      .finally(() => mounted && setIsLoadingList(false));
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (!idA || !idB) {
      setComparison(null);
      setError(null);
      return;
    }
    // FR-010 — a própria UI evita o caso trivial (mesmo benchmark nos dois
    // lados) antes de bater na API; o backend também recusa (US3 Acceptance
    // Scenario 2), tratado abaixo como defesa em profundidade.
    if (idA === idB) {
      setComparison(null);
      setError("Escolha dois benchmarks diferentes pra comparar.");
      return;
    }
    let cancelled = false;
    setIsComparing(true);
    setError(null);
    fetchAPI(`/benchmarks/benchmarks/comparar/?benchmark_a=${idA}&benchmark_b=${idB}`)
      .then((data: ComparePayload) => {
        if (!cancelled) {
          setComparison(data);
          // Adiciona ou atualiza no histórico de comparações salvas
          const item: ComparisonHistoryItem = {
            id: `${data.benchmark_a.id}_${data.benchmark_b.id}`,
            idA: data.benchmark_a.id,
            nameA: data.benchmark_a.name,
            idB: data.benchmark_b.id,
            nameB: data.benchmark_b.name,
            timestamp: new Date().toISOString(),
            identicalConfig: data.config_diff.identical,
          };
          setHistory((prev) => {
            const filtered = prev.filter(
              (h) => !( (h.idA === item.idA && h.idB === item.idB) || (h.idA === item.idB && h.idB === item.idA) )
            );
            return [item, ...filtered].slice(0, 20);
          });
        }
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof APIError) {
          setError(err.data?.error || "Não foi possível comparar esses benchmarks.");
        } else {
          setError("Falha ao comparar. Tente novamente.");
        }
        setComparison(null);
        console.error("Erro ao comparar benchmarks:", err);
      })
      .finally(() => {
        if (!cancelled) setIsComparing(false);
      });
    return () => {
      cancelled = true;
    };
  }, [idA, idB, setHistory]);

  const optionsForB = useMemo(() => benchmarks.filter((b) => b.id !== idA), [benchmarks, idA]);
  const optionsForA = useMemo(() => benchmarks.filter((b) => b.id !== idB), [benchmarks, idB]);

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-6xl space-y-8 p-6 md:p-12"
    >
      <header className="border-b-2 border-border pb-6">
        <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
          <Scale className="h-8 w-8 text-primary" />
          COMPARAR
        </h1>
        <p className="mt-1 max-w-xl font-mono text-sm uppercase tracking-wider text-muted-foreground">
          Desempenho, qualidade e recursos entre dois benchmarks finalizados
        </p>
      </header>

      {/* Seletores */}
      <div className="flex flex-wrap items-center gap-4 rounded-sm border border-border bg-card p-4">
        <div className="flex flex-1 items-center gap-3">
          <span className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">Benchmark A</span>
          <Select value={idA} onValueChange={setIdA} disabled={isLoadingList}>
            <SelectTrigger className="h-9 flex-1 rounded-sm font-mono text-xs">
              <SelectValue placeholder="Selecione..." />
            </SelectTrigger>
            <SelectContent>
              {optionsForA.map((b) => (
                <SelectItem key={b.id} value={b.id}>
                  {b.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <ArrowRight className="hidden h-4 w-4 text-muted-foreground sm:block" />
        <div className="flex flex-1 items-center gap-3">
          <span className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">Benchmark B</span>
          <Select value={idB} onValueChange={setIdB} disabled={isLoadingList}>
            <SelectTrigger className="h-9 flex-1 rounded-sm font-mono text-xs">
              <SelectValue placeholder="Selecione..." />
            </SelectTrigger>
            <SelectContent>
              {optionsForB.map((b) => (
                <SelectItem key={b.id} value={b.id}>
                  {b.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
      </div>

      {/* Histórico de Comparações */}
      {history.length > 0 && (
        <div className="rounded-sm border-2 border-border bg-card p-4 space-y-3">
          <div className="flex items-center justify-between border-b border-border/60 pb-2.5">
            <div className="flex items-center gap-2">
              <History className="h-4 w-4 text-primary" />
              <h2 className="font-mono text-xs font-bold uppercase tracking-wider text-foreground">
                Histórico de Comparações ({history.length})
              </h2>
            </div>
            <div className="flex items-center gap-2">
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowHistory(!showHistory)}
                className="h-7 px-2 font-mono text-[10px] uppercase text-muted-foreground hover:text-foreground"
              >
                {showHistory ? (
                  <>
                    Ocultar <ChevronUp className="ml-1 h-3 w-3" />
                  </>
                ) : (
                  <>
                    Expandir <ChevronDown className="ml-1 h-3 w-3" />
                  </>
                )}
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={clearHistory}
                className="h-7 px-2 font-mono text-[10px] text-destructive hover:bg-destructive/10 hover:text-destructive border-destructive/30"
              >
                <Trash2 className="mr-1 h-3 w-3" />
                Limpar
              </Button>
            </div>
          </div>

          {showHistory && (
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 pt-1">
              {history.map((item) => {
                const isActive = (idA === item.idA && idB === item.idB) || (idA === item.idB && idB === item.idA);
                return (
                  <div
                    key={item.id}
                    onClick={() => loadFromHistory(item)}
                    className={`group relative flex flex-col justify-between rounded-sm border p-3 cursor-pointer transition-all hover:border-primary ${
                      isActive
                        ? "border-primary bg-primary/5 shadow-sm"
                        : "border-border/80 bg-background/50 hover:bg-card"
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-1.5 font-mono text-xs font-semibold text-foreground truncate min-w-0">
                        <span className="truncate" title={item.nameA}>{item.nameA}</span>
                        <span className="text-primary font-bold text-[10px] px-1 bg-muted rounded shrink-0">VS</span>
                        <span className="truncate" title={item.nameB}>{item.nameB}</span>
                      </div>
                      <Button
                        variant="ghost"
                        size="icon"
                        onClick={(e) => removeFromHistory(item.id, e)}
                        className="h-6 w-6 shrink-0 text-muted-foreground opacity-0 group-hover:opacity-100 hover:text-destructive transition-opacity"
                        title="Remover do histórico"
                      >
                        <X className="h-3 w-3" />
                      </Button>
                    </div>

                    <div className="mt-2.5 flex items-center justify-between text-[10px] font-mono text-muted-foreground">
                      <span className="flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        {formatDate(item.timestamp)}
                      </span>
                      {item.identicalConfig !== undefined && (
                        <Badge
                          variant="outline"
                          className={`px-1.5 py-0 text-[9px] font-mono ${
                            item.identicalConfig
                              ? "border-emerald-500/30 text-emerald-600 dark:text-emerald-400"
                              : "border-amber-500/30 text-amber-600 dark:text-amber-400"
                          }`}
                        >
                          {item.identicalConfig ? "Idênticas" : "Diferentes"}
                        </Badge>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {isLoadingList ? (
        <div className="flex min-h-[20vh] items-center justify-center">
          <Loader2 className="h-6 w-6 animate-spin text-primary" />
        </div>
      ) : benchmarks.length < 2 ? (
        <div className="rounded-sm border-2 border-dashed border-border bg-card/50 p-8 text-center font-mono">
          <Scale className="mx-auto h-8 w-8 text-muted-foreground/60 mb-2" />
          <p className="text-sm font-semibold text-foreground">É preciso pelo menos 2 benchmarks finalizados</p>
          <p className="mt-1 text-xs text-muted-foreground">
            Só há {benchmarks.length} benchmark{benchmarks.length === 1 ? "" : "s"} concluído(s) no momento.{" "}
            <Link href="/resultados" className="text-primary hover:underline">
              Ver resultados
            </Link>
          </p>
        </div>
      ) : isComparing ? (
        <div className="flex min-h-[30vh] items-center justify-center">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      ) : error ? (
        // FR-010 — mensagem do backend exibida tal como veio (mesmo benchmark
        // nos dois lados, benchmark sem execução concluída, params inválidos, 404).
        <div className="rounded-sm border-2 border-destructive/30 bg-destructive/5 p-6 text-center font-mono">
          <p className="text-sm font-semibold text-destructive">{error}</p>
        </div>
      ) : !comparison ? (
        <div className="rounded-sm border-2 border-dashed border-border bg-card/50 p-8 text-center font-mono">
          <Scale className="mx-auto h-8 w-8 text-muted-foreground/60 mb-2" />
          <p className="text-sm font-semibold text-foreground">Selecione dois benchmarks pra comparar</p>
        </div>
      ) : (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4">
            <div className="rounded-sm border-2 border-border bg-card p-4 text-center">
              <p className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">A</p>
              <p className="font-semibold text-foreground">{comparison.benchmark_a.name}</p>
              <p className="mt-1 font-mono text-[11px] text-muted-foreground">
                {describeSide(comparison.config_diff, "a")}
              </p>
            </div>
            <div className="rounded-sm border-2 border-border bg-card p-4 text-center">
              <p className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">B</p>
              <p className="font-semibold text-foreground">{comparison.benchmark_b.name}</p>
              <p className="mt-1 font-mono text-[11px] text-muted-foreground">
                {describeSide(comparison.config_diff, "b")}
              </p>
            </div>
          </div>

          {/* Desempenho */}
          <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
            <div className="flex h-8 items-center border-b border-border bg-muted/50 px-4">
              <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                Desempenho
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono text-xs">
                <thead>
                  <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                    <th className="px-4 py-2">Métrica</th>
                    <th className="px-4 py-2">A</th>
                    <th className="px-4 py-2">B</th>
                  </tr>
                </thead>
                <tbody>
                  <MetricRow label="Latência média" digits={2} unit="s" {...comparison.metrics.performance.latency_seconds_mean} />
                  <MetricRow label="Latência p95" digits={2} unit="s" {...comparison.metrics.performance.latency_seconds_p95} />
                  <MetricRow label="Throughput médio" digits={1} unit="tok/s" {...comparison.metrics.performance.throughput_tps_mean} />
                  <MetricRow label="Taxa de sucesso" digits={0} unit="%" {...comparison.metrics.performance.success_rate} />
                  <MetricRow
                    label="Amostra (n)"
                    digits={0}
                    a={comparison.metrics.performance.sample_size.a}
                    b={comparison.metrics.performance.sample_size.b}
                  />
                  <BoolRow
                    label="Amostra warm insuficiente"
                    a={!comparison.metrics.performance.has_sufficient_warm_samples.a}
                    b={!comparison.metrics.performance.has_sufficient_warm_samples.b}
                  />
                </tbody>
              </table>
            </div>
          </div>

          {/* Recursos */}
          <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
            <div className="flex h-8 items-center border-b border-border bg-muted/50 px-4">
              <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                Consumo de Recursos
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono text-xs">
                <thead>
                  <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                    <th className="px-4 py-2">Métrica</th>
                    <th className="px-4 py-2">A</th>
                    <th className="px-4 py-2">B</th>
                  </tr>
                </thead>
                <tbody>
                  <MetricRow
                    label="RAM pico"
                    digits={0}
                    unit="MB"
                    available={comparison.metrics.resources.available_a && comparison.metrics.resources.available_b}
                    {...comparison.metrics.resources.peak_ram_mb}
                  />
                  <MetricRow
                    label="CPU% médio"
                    digits={0}
                    unit="%"
                    available={comparison.metrics.resources.available_a && comparison.metrics.resources.available_b}
                    {...comparison.metrics.resources.avg_cpu_percent}
                  />
                  <MetricRow
                    label="Clock médio"
                    digits={0}
                    unit="MHz"
                    available={comparison.metrics.resources.available_a && comparison.metrics.resources.available_b}
                    {...comparison.metrics.resources.avg_cpu_freq_mhz}
                  />
                  <MetricRow
                    label="Temperatura média"
                    digits={0}
                    unit="°C"
                    available={comparison.metrics.resources.available_a && comparison.metrics.resources.available_b}
                    {...comparison.metrics.resources.avg_temperature_celsius}
                  />
                  <BoolRow
                    label="Throttling suspeito"
                    a={comparison.metrics.resources.throttling_suspected.a}
                    b={comparison.metrics.resources.throttling_suspected.b}
                  />
                </tbody>
              </table>
            </div>
          </div>

          {/* Qualidade */}
          <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
            <div className="flex h-8 items-center border-b border-border bg-muted/50 px-4">
              <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                Qualidade
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left font-mono text-xs">
                <thead>
                  <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                    <th className="px-4 py-2">Métrica</th>
                    <th className="px-4 py-2">A</th>
                    <th className="px-4 py-2">B</th>
                  </tr>
                </thead>
                <tbody>
                  <MetricRow
                    label="Nota média (Judge)"
                    digits={0}
                    unit="%"
                    available={comparison.metrics.quality.available_a && comparison.metrics.quality.available_b}
                    a={comparison.metrics.quality.avg_score.a != null ? comparison.metrics.quality.avg_score.a * 100 : null}
                    b={comparison.metrics.quality.avg_score.b != null ? comparison.metrics.quality.avg_score.b * 100 : null}
                    favorable={comparison.metrics.quality.avg_score.favorable}
                  />
                </tbody>
              </table>
            </div>
          </div>

          {/* Disco */}
          {comparison.metrics.disk.models.length > 0 && (
            <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
              <div className="flex h-8 items-center gap-2 border-b border-border bg-muted/50 px-4">
                <HardDrive className="h-3.5 w-3.5 text-muted-foreground" />
                <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                  Tamanho em Disco por Modelo
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left font-mono text-xs">
                  <thead>
                    <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                      <th className="px-4 py-2">Modelo</th>
                      <th className="px-4 py-2">A</th>
                      <th className="px-4 py-2">B</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.metrics.disk.models.map((m) => (
                      <tr key={m.model_name} className="border-b border-border/50">
                        <td className="px-4 py-2.5 text-foreground">{m.model_name}</td>
                        <td className="px-4 py-2.5">{formatBytes(m.a)}</td>
                        <td className="px-4 py-2.5">{formatBytes(m.b)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Diferenças de configuração */}
          <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
            <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
              <span className="flex items-center gap-2 font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                <Settings2 className="h-3.5 w-3.5" /> Diferenças de Configuração
              </span>
              <Badge
                variant="outline"
                className={`font-mono text-[10px] uppercase ${
                  comparison.config_diff.identical
                    ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400"
                    : "border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-400"
                }`}
              >
                {comparison.config_diff.identical ? "Configuração idêntica" : "Configurações diferentes"}
              </Badge>
            </div>
            <div className="space-y-4 p-4 text-xs font-mono">
              {comparison.config_diff.differences.length > 0 && (
                <table className="w-full text-left">
                  <thead>
                    <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                      <th className="py-1.5 pr-4">Aspecto</th>
                      <th className="py-1.5 pr-4">A</th>
                      <th className="py-1.5">B</th>
                    </tr>
                  </thead>
                  <tbody>
                    {comparison.config_diff.differences.map((d) => (
                      <tr key={d.aspect} className="border-b border-border/40">
                        <td className="py-1.5 pr-4 text-muted-foreground">{d.aspect}</td>
                        <td className="py-1.5 pr-4">{String(d.a)}</td>
                        <td className="py-1.5">{String(d.b)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1.5">
                  <span className="flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-muted-foreground">
                    <Layers className="h-3 w-3" /> Modelos
                  </span>
                  <p className="text-foreground">
                    Comuns: {comparison.config_diff.models.common.join(", ") || "—"}
                  </p>
                  {comparison.config_diff.models.only_a.length > 0 && (
                    <p className="text-muted-foreground">Só em A: {comparison.config_diff.models.only_a.join(", ")}</p>
                  )}
                  {comparison.config_diff.models.only_b.length > 0 && (
                    <p className="text-muted-foreground">Só em B: {comparison.config_diff.models.only_b.join(", ")}</p>
                  )}
                </div>
                <div className="space-y-1.5">
                  <span className="flex items-center gap-1.5 text-[10px] uppercase tracking-widest text-muted-foreground">
                    <Layers className="h-3 w-3" /> Perfis de Hardware
                  </span>
                  <p className="text-foreground">
                    Comuns: {comparison.config_diff.hardware_profiles.common.join(", ") || "—"}
                  </p>
                  {comparison.config_diff.hardware_profiles.only_a.length > 0 && (
                    <p className="text-muted-foreground">
                      Só em A: {comparison.config_diff.hardware_profiles.only_a.join(", ")}
                    </p>
                  )}
                  {comparison.config_diff.hardware_profiles.only_b.length > 0 && (
                    <p className="text-muted-foreground">
                      Só em B: {comparison.config_diff.hardware_profiles.only_b.join(", ")}
                    </p>
                  )}
                </div>
              </div>
            </div>
          </div>

          {/* Exportar PDF (matriz comparativa) */}
          <div className="flex justify-end pt-2">
            <Button
              onClick={handleExportPdf}
              disabled={exporting}
              className="gap-2 rounded-sm border-2 border-primary font-mono text-xs font-bold uppercase tracking-wider"
            >
              {exporting ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
              Exportar PDF
            </Button>
          </div>
        </div>
      )}
    </motion.div>
  );
}
