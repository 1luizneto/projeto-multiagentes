"use client";

import { useEffect, useMemo, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { motion } from "framer-motion";
import {
  ArrowLeft,
  BarChart3,
  Download,
  Eye,
  Filter,
  Layers,
  Cpu,
  TerminalSquare,
  CheckCircle2,
  Clock,
  Sparkles,
  Zap,
  HelpCircle,
  FileCheck,
  Snowflake,
  Flame,
  Thermometer,
  Gauge,
  MemoryStick,
  Trophy,
  Loader2,
  Ban,
  Wand2,
} from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { fetchAPI, APIError } from "@/lib/api";
import { formatModelDisplayName } from "@/lib/utils";

// data-model.md "Resultado de Execução" — blocos reais vindos de
// GET /benchmarks/{id}/exportar-resultados/ (US-19), não mais o proxy
// de qualidade Jaccard nem response_time usado como TTFT.
type LatencyMetrics = {
  total_duration_ns?: number | null;
  load_duration_ns?: number | null;
  prompt_eval_count?: number | null;
  eval_count?: number | null;
  eval_duration_ns?: number | null;
  tokens_per_second?: number | null;
  ttft_ms?: number | null;
} | null;

type ResourceMetrics = {
  peak_ram_mb?: number | null;
  avg_cpu_percent?: number | null;
  avg_cpu_freq_mhz?: number | null;
  min_cpu_freq_mhz?: number | null;
  avg_temperature_celsius?: number | null;
  max_temperature_celsius?: number | null;
  throttling_suspected?: boolean | null;
  throttling_reason?: string | null;
} | null;

type QualityEvaluation = {
  score?: number | null;
  rationale?: string | null;
  judge_model?: string | null;
  evaluated_at?: string | null;
} | null;

type ExecutionResult = {
  execution_id: string;
  model_name?: string | null;
  prompt_label?: string | null;
  hardware_profile?: { id: string; name: string } | null;
  attempt_number?: number;
  status: string;
  generated_response?: string | null;
  response_time?: number | null;
  generated_tokens?: number | null;
  is_cold_start?: boolean | null;
  error?: string | null;
  quality_evaluation?: QualityEvaluation;
  latency_metrics?: LatencyMetrics;
  resource_metrics?: ResourceMetrics;
};

type ExportPayload = {
  benchmark?: { id: string; name: string; status: string };
  results: ExecutionResult[];
};

// US-20c — data-model.md "Célula da Matriz Comparativa"
type MatrixCell = {
  model_id: string;
  model_name: string;
  hardware_profile_id: string;
  hardware_profile_name: string;
  status: "dados_disponiveis" | "sem_dados";
  latency_seconds_median: number | null;
  quality_score_mean: number | null;
  // "acuracia" (classificação com gabarito) ou "juiz" (nota do LLM juiz).
  quality_source?: "acuracia" | "juiz" | null;
  resource_peak_ram_mb: number | null;
  pareto_optimal: boolean | null;
};

type MatrixPayload = {
  pareto_axes: string[];
  cells: MatrixCell[];
};

type SlmModelItem = { id: string; name: string; tag: string };
type PromptItem = { id: string; label: string; text: string; type?: "TEXT" | "MULTIMODAL"; image_base64?: string | null; image_format?: string | null; expected_response?: string | null};


type Agg = {
  modelRaw: string;
  modelDisplay: string;
  profile: string;
  tps: number | null;
  ttftS: number | null;
  ramMb: number | null;
  cpuPct: number | null;
  clockMhz: number | null;
  tempC: number | null;
  n: number;
};

// `exportar-resultados/` (US-19) devolve `model_name` como
// `execution.model.get_exact_version()` (ex.: "llama3.2@sha256:baf6a787..."),
// diferente do "name:tag" já usado no resto do frontend — extrai só a base
// pra casar com `modelDisplayMap` (chaveado por `m.name`/`m.id` de
// /benchmarks/modelos/). Confirmado batendo no endpoint real durante a
// implementação desta US.
function baseModelName(raw?: string | null): string {
  if (!raw) return "";
  return raw.split("@")[0];
}

function mean(xs: number[]) {
  if (!xs.length) return null;
  return xs.reduce((a, b) => a + b, 0) / xs.length;
}

function downloadBlob(filename: string, content: string, type: string) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function BarChart({ data }: { data: { label: string; value: number }[] }) {
  const max = Math.max(...data.map((d) => d.value), 0.001);
  return (
    <div className="flex h-56 items-end gap-3 px-2 pt-6">
      {data.map((d) => (
        <div key={d.label} className="flex flex-1 flex-col items-center gap-2">
          <span className="font-mono text-[10px] text-muted-foreground">{d.value.toFixed(1)}</span>
          <div
            className="w-full rounded-sm bg-primary/80 transition-all duration-300"
            style={{ height: `${Math.max(8, (d.value / max) * 160)}px` }}
          />
          <span className="truncate max-w-[80px] font-mono text-[9px] uppercase tracking-wider text-muted-foreground" title={d.label}>
            {d.label}
          </span>
        </div>
      ))}
      {data.length === 0 && (
        <div className="flex h-full w-full items-center justify-center font-mono text-xs text-muted-foreground">
          Sem dados disponíveis
        </div>
      )}
    </div>
  );
}

function LineChart({ data }: { data: { label: string; value: number }[] }) {
  if (data.length < 2) {
    return <p className="p-8 text-center font-mono text-xs text-muted-foreground">Sem série suficiente.</p>;
  }
  const max = Math.max(...data.map((d) => d.value), 0.001);
  const min = Math.min(...data.map((d) => d.value), 0);
  const w = 560;
  const h = 180;
  const pts = data.map((d, i) => {
    const x = (i / (data.length - 1)) * (w - 24) + 12;
    const y = h - 20 - ((d.value - min) / (max - min || 1)) * (h - 40);
    return `${x},${y}`;
  });
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-56 w-full">
      <polyline fill="none" stroke="var(--primary)" strokeWidth="2" points={pts.join(" ")} />
      {data.map((d, i) => {
        const [x, y] = pts[i].split(",").map(Number);
        return <circle key={d.label} cx={x} cy={y} r="3" fill="var(--primary)" />;
      })}
    </svg>
  );
}

// FR-004 — indicação explícita de indisponível, nunca "0" nem "—" genérico
// indistinguível de zero real.
function MetricValue({ value, unit, digits = 1 }: { value: number | null | undefined; unit?: string; digits?: number }) {
  if (value === null || value === undefined) {
    return (
      <span className="inline-flex items-center gap-1 text-muted-foreground/70" title="Não foi possível coletar esta métrica nesta execução">
        <Ban className="h-3 w-3" /> indisponível
      </span>
    );
  }
  return (
    <strong className="text-foreground font-mono">
      {value.toFixed(digits)}
      {unit ? ` ${unit}` : ""}
    </strong>
  );
}

export default function ResultadosBenchmarkPage() {
  const params = useParams<{ id: string }>();
  const id = params?.id;

  const [benchmarkName, setBenchmarkName] = useState<string>("");
  const [modelsList, setModelsList] = useState<SlmModelItem[]>([]);
  const [promptsList, setPromptsList] = useState<PromptItem[]>([]);
  const [results, setResults] = useState<ExecutionResult[]>([]);
  const [matrix, setMatrix] = useState<MatrixPayload | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);

  // Filters
  const [modelFilter, setModelFilter] = useState("ALL");
  const [profileFilter, setProfileFilter] = useState("ALL");
  const [promptFilter, setPromptFilter] = useState("ALL");
  const [metric, setMetric] = useState<"tps" | "ttft" | "ram" | "cpu" | "clock" | "temp">("tps");

  // Inspect Modal State
  const [inspectedModel, setInspectedModel] = useState<string | null>(null);

  // US2 — Avaliar Qualidade (FR-006/FR-007)
  const [forcarReavaliacao, setForcarReavaliacao] = useState(false);
  const [isEvaluating, setIsEvaluating] = useState(false);

  const modelDisplayMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const m of modelsList) {
      const formatted = formatModelDisplayName(m.name, m.tag);
      map.set(m.name, formatted);
      map.set(m.id, formatted);
    }
    return map;
  }, [modelsList]);

  const promptMap = useMemo(() => {
    const map = new Map<string, PromptItem>();
    for (const p of promptsList) {
      map.set(p.id, p);
      map.set(p.label, p);
    }
    return map;
  }, [promptsList]);

  const loadDependencies = useCallback(async () => {
    try {
      const [modelsData, promptsData] = await Promise.all([
        fetchAPI("/benchmarks/modelos/").catch(() => []),
        fetchAPI("/benchmarks/prompts/").catch(() => []),
      ]);
      if (Array.isArray(modelsData)) setModelsList(modelsData);
      if (Array.isArray(promptsData)) setPromptsList(promptsData);
    } catch (err) {
      console.error("Erro ao carregar metadados:", err);
    }
  }, []);

  // contracts/telas-e-endpoints-consumidos.md — fonte principal dos
  // resultados: exportar-resultados/ (dados reais) + matriz-comparativa/
  // (US-20c, Pareto). Nenhum dos dois é tocado por esta chamada — GET puro.
  const loadData = useCallback(async () => {
    if (!id) return;
    try {
      setIsLoading(true);
      const [exportData, matrixData] = await Promise.all([
        fetchAPI(`/benchmarks/benchmarks/${id}/exportar-resultados/`) as Promise<ExportPayload>,
        fetchAPI(`/benchmarks/benchmarks/${id}/matriz-comparativa/`).catch(() => null) as Promise<MatrixPayload | null>,
      ]);
      setBenchmarkName(exportData?.benchmark?.name || "");
      setResults(Array.isArray(exportData?.results) ? exportData.results : []);
      setMatrix(matrixData);
      setNotFound(false);
    } catch (err) {
      if (err instanceof APIError && err.status === 404) {
        setNotFound(true);
      }
      console.error("Erro ao carregar resultados:", err);
      setResults([]);
    } finally {
      setIsLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadDependencies();
  }, [loadDependencies]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // T011/T012/T013 — US2: dispara POST .../avaliar/, depois recarrega via
  // exportar-resultados/ (mesma fonte de T005) pra refletir a avaliação
  // corrente por execução. FR-007: por padrão só avalia o que ainda não
  // foi avaliado — forcarReavaliacao é a opção explícita pra reprocessar.
  const handleAvaliar = async () => {
    if (!id) return;
    setIsEvaluating(true);
    try {
      const res = await fetchAPI(`/benchmarks/benchmarks/${id}/avaliar/`, {
        method: "POST",
        body: JSON.stringify({ forcar_reavaliacao: forcarReavaliacao }),
      });
      const evaluatedCount = Array.isArray(res?.evaluated) ? res.evaluated.length : 0;
      const keptCount = Array.isArray(res?.kept) ? res.kept.length : 0;
      // `failures` é uma das 5 categorias do contrato (avaliar-qualidade.md) —
      // execuções elegíveis cuja chamada ao juiz falhou (erro/timeout do
      // serviço externo, ex.: 503 do Gemini). Antes disso não era checado
      // aqui, então um lote inteiro podia falhar sem nenhum aviso na tela,
      // mesmo com outras execuções avaliadas com sucesso (achado real do
      // usuário: "diz que X% foi avaliada" sem indicar que o resto falhou).
      const failuresCount = Array.isArray(res?.failures) ? res.failures.length : 0;

      if (evaluatedCount === 0 && keptCount === 0 && failuresCount === 0) {
        // G3 (Edge Case spec.md) — nada elegível (missing_ground_truth/not_completed
        // preenchem o resto), nunca deixar parecer que o botão falhou silenciosamente.
        toast.info("Nenhuma execução com gabarito e concluída pra avaliar neste benchmark.");
      } else {
        const parts: string[] = [];
        if (evaluatedCount > 0) parts.push(`${evaluatedCount} ${forcarReavaliacao ? "reavaliada(s)" : "avaliada(s)"}`);
        if (keptCount > 0) parts.push(`${keptCount} já avaliada(s) mantida(s)`);
        const summary = parts.length ? parts.join(", ") : "nenhuma resposta nova avaliada";

        if (failuresCount > 0) {
          // FR-009 — falha parcial também precisa ser comunicada com clareza,
          // não só a falta de GEMINI_API_KEY (400). Erro do serviço externo
          // (503/timeout) não é bloqueante nem apaga o que já deu certo, mas
          // o usuário precisa saber que sobrou execução sem avaliação.
          toast.warning(
            `${summary}. ${failuresCount} falharam ao avaliar (erro do serviço externo) — pode tentar de novo depois.`
          );
        } else {
          toast.success(`${summary}.`);
        }
      }
      await loadData();
    } catch (err) {
      if (err instanceof APIError && err.status === 400) {
        // FR-009 — GEMINI_API_KEY ausente no backend: mensagem do backend
        // tal como veio, sem reformular.
        toast.error(err.data?.error || "Avaliação de qualidade indisponível.");
      } else {
        toast.error("Falha ao avaliar qualidade. Tente novamente.");
        console.error("Erro ao avaliar qualidade:", err);
      }
    } finally {
      setIsEvaluating(false);
    }
  };

  const availableModels = useMemo(() => {
    const rawNames = [...new Set(results.map((e) => baseModelName(e.model_name)).filter(Boolean))];
    return rawNames.map((name) => ({ raw: name, display: modelDisplayMap.get(name) || name }));
  }, [results, modelDisplayMap]);

  const availableProfiles = useMemo(() => {
    return [...new Set(results.map((e) => e.hardware_profile?.name).filter(Boolean))] as string[];
  }, [results]);

  const availablePrompts = useMemo(() => {
    return [...new Set(results.map((e) => e.prompt_label).filter(Boolean))] as string[];
  }, [results]);

  const filtered = useMemo(() => {
    return results.filter((e) => {
      if (modelFilter !== "ALL" && baseModelName(e.model_name) !== modelFilter) return false;
      if (profileFilter !== "ALL" && e.hardware_profile?.name !== profileFilter) return false;
      if (promptFilter !== "ALL" && e.prompt_label !== promptFilter) return false;
      return true;
    });
  }, [results, modelFilter, profileFilter, promptFilter]);

  // T006 — agregados agora vêm de latency_metrics/resource_metrics reais,
  // não mais de response_time-como-TTFT nem de metrics.ram_peak_gb (chave
  // que nunca existiu).
  const aggregates: Agg[] = useMemo(() => {
    const map = new Map<string, ExecutionResult[]>();
    for (const e of filtered) {
      const key = `${baseModelName(e.model_name)}|${e.hardware_profile?.name}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(e);
    }
    return [...map.entries()].map(([key, rows]) => {
      const [modelRaw, profile] = key.split("|");
      const tps = rows.map((r) => r.latency_metrics?.tokens_per_second).filter((n): n is number => n != null);
      const ttftS = rows
        .map((r) => r.latency_metrics?.ttft_ms)
        .filter((n): n is number => n != null)
        .map((ms) => ms / 1000);
      const ramMb = rows.map((r) => r.resource_metrics?.peak_ram_mb).filter((n): n is number => n != null);
      const cpuPct = rows.map((r) => r.resource_metrics?.avg_cpu_percent).filter((n): n is number => n != null);
      // T026 (Convergence) — clock/temperatura já vinham em resource_metrics
      // por execução, mas não eram agregados por modelo×perfil (FR-003 pede
      // os dois nesse nível, não só no card de execução individual).
      const clockMhz = rows.map((r) => r.resource_metrics?.avg_cpu_freq_mhz).filter((n): n is number => n != null);
      const tempC = rows.map((r) => r.resource_metrics?.avg_temperature_celsius).filter((n): n is number => n != null);
      const modelDisplay = modelDisplayMap.get(modelRaw) || modelRaw;

      return {
        modelRaw: modelRaw === "undefined" ? "—" : modelRaw,
        modelDisplay: modelDisplay === "undefined" ? "—" : modelDisplay,
        profile: profile === "undefined" ? "—" : profile,
        tps: mean(tps),
        ttftS: mean(ttftS),
        ramMb: mean(ramMb),
        cpuPct: mean(cpuPct),
        clockMhz: mean(clockMhz),
        tempC: mean(tempC),
        n: rows.length,
      };
    });
  }, [filtered, modelDisplayMap]);

  const matrixModels = useMemo(() => {
    const seen = new Set<string>();
    const list: { raw: string; display: string }[] = [];
    for (const a of aggregates) {
      if (!seen.has(a.modelRaw)) {
        seen.add(a.modelRaw);
        list.push({ raw: a.modelRaw, display: a.modelDisplay });
      }
    }
    return list;
  }, [aggregates]);

  const summaryProfiles = useMemo(() => [...new Set(aggregates.map((a) => a.profile))], [aggregates]);

  const byProfile = useMemo(() => {
    return summaryProfiles.map((profile) => {
      const rows = aggregates.filter((a) => a.profile === profile && a.tps != null);
      return { label: profile, value: mean(rows.map((r) => r.tps as number)) ?? 0 };
    });
  }, [summaryProfiles, aggregates]);

  const ttftSeries = useMemo(() => {
    return summaryProfiles.map((profile) => {
      const rows = aggregates.filter((a) => a.profile === profile && a.ttftS != null);
      return { label: profile, value: mean(rows.map((r) => r.ttftS as number)) ?? 0 };
    });
  }, [summaryProfiles, aggregates]);

  const kpis = useMemo(() => {
    return {
      runs: filtered.length,
      tps: mean(aggregates.map((a) => a.tps).filter((n): n is number => n != null)),
      ttft: mean(aggregates.map((a) => a.ttftS).filter((n): n is number => n != null)),
      // Visibilidade direta do que "Avaliar Qualidade" produziu, sem precisar
      // abrir o inspetor de nenhum modelo pra descobrir — achado real do
      // usuário: dava pra ver que algo tinha sido avaliado (toast/matriz),
      // mas não onde checar o resultado.
      evaluated: filtered.filter((e) => e.quality_evaluation != null).length,
    };
  }, [filtered, aggregates]);

  const inspectedExecutions = useMemo(() => {
    if (!inspectedModel) return [];
    return filtered.filter((e) => baseModelName(e.model_name) === inspectedModel);
  }, [filtered, inspectedModel]);

  const exportJson = () =>
    downloadBlob(`resultados-${id}.json`, JSON.stringify(aggregates, null, 2), "application/json");

  const exportCsv = () => {
    const header = "model,profile,tok_s,ttft_s,ram_mb,cpu_pct,clock_mhz,temp_c,n\n";
    const body = aggregates
      .map((a) =>
        [a.modelDisplay, a.profile, a.tps ?? "", a.ttftS ?? "", a.ramMb ?? "", a.cpuPct ?? "", a.clockMhz ?? "", a.tempC ?? "", a.n].join(",")
      )
      .join("\n");
    downloadBlob(`resultados-${id}.csv`, header + body, "text/csv");
  };

  const cellValue = (modelRaw: string, profile: string) => {
    const rows = aggregates.filter((a) => a.modelRaw === modelRaw && a.profile === profile);
    if (!rows.length) return null;
    if (metric === "tps") return mean(rows.map((r) => r.tps).filter((n): n is number => n != null));
    if (metric === "ttft") return mean(rows.map((r) => r.ttftS).filter((n): n is number => n != null));
    if (metric === "ram") return mean(rows.map((r) => r.ramMb).filter((n): n is number => n != null));
    if (metric === "cpu") return mean(rows.map((r) => r.cpuPct).filter((n): n is number => n != null));
    if (metric === "clock") return mean(rows.map((r) => r.clockMhz).filter((n): n is number => n != null));
    return mean(rows.map((r) => r.tempC).filter((n): n is number => n != null));
  };

  if (isLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }

  if (notFound) {
    return (
      <div className="mx-auto max-w-3xl p-12 text-center font-mono">
        <p className="text-sm text-muted-foreground">Benchmark não encontrado.</p>
        <Link href="/resultados" className="mt-4 inline-flex items-center gap-2 text-primary hover:underline">
          <ArrowLeft className="h-4 w-4" /> Voltar pra lista de resultados
        </Link>
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-7xl space-y-8 p-6 md:p-12"
    >
      <header className="flex flex-col gap-4 border-b-2 border-border pb-6 md:flex-row md:items-end md:justify-between">
        <div>
          <Link
            href="/resultados"
            className="mb-2 inline-flex items-center gap-1.5 font-mono text-[11px] uppercase tracking-wider text-muted-foreground hover:text-primary"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Resultados
          </Link>
          <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
            <BarChart3 className="h-8 w-8 text-primary" />
            {benchmarkName || "RESULTADOS"}
          </h1>
          <p className="mt-1 max-w-xl font-mono text-sm uppercase tracking-wider text-muted-foreground">
            Métricas reais, matriz comparativa e trade-offs
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-2 rounded-sm border border-border bg-card px-3 py-2">
            <Switch
              id="forcar-reavaliacao"
              size="sm"
              checked={forcarReavaliacao}
              onCheckedChange={setForcarReavaliacao}
              disabled={isEvaluating}
            />
            <Label htmlFor="forcar-reavaliacao" className="cursor-pointer font-mono text-[10px] uppercase tracking-wider text-muted-foreground">
              Forçar reavaliação
            </Label>
          </div>
          <Button
            onClick={handleAvaliar}
            disabled={isEvaluating || results.length === 0}
            className="rounded-sm font-mono text-xs uppercase tracking-wider"
            title="Dispara a avaliação de qualidade (LLM-as-judge) das respostas deste benchmark"
          >
            {isEvaluating ? (
              <Loader2 className="mr-2 h-3.5 w-3.5 animate-spin" />
            ) : (
              <Wand2 className="mr-2 h-3.5 w-3.5" />
            )}
            {isEvaluating ? "Avaliando..." : "Avaliar Qualidade"}
          </Button>
          <Button variant="outline" onClick={exportCsv} className="rounded-sm font-mono text-xs uppercase tracking-wider">
            <Download className="mr-2 h-3.5 w-3.5" /> CSV
          </Button>
          <Button variant="outline" onClick={exportJson} className="rounded-sm font-mono text-xs uppercase tracking-wider">
            <Download className="mr-2 h-3.5 w-3.5" /> JSON
          </Button>
        </div>
      </header>

      {/* Barra de Filtros */}
      <div className="flex flex-wrap items-center gap-3 rounded-sm border border-border bg-card p-3">
        <div className="flex items-center gap-1.5 font-mono text-[10px] uppercase tracking-widest text-muted-foreground">
          <Filter className="h-3.5 w-3.5 text-muted-foreground" />
          <span>Filtros</span>
        </div>

        <Select value={modelFilter} onValueChange={setModelFilter}>
          <SelectTrigger className="h-9 w-44 rounded-sm font-mono text-xs">
            <SelectValue placeholder="Modelo" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">Todos modelos</SelectItem>
            {availableModels.map((m) => (
              <SelectItem key={m.raw} value={m.raw}>
                {m.display}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select value={profileFilter} onValueChange={setProfileFilter}>
          <SelectTrigger className="h-9 w-40 rounded-sm font-mono text-xs">
            <SelectValue placeholder="Perfil" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">Todos perfis</SelectItem>
            {availableProfiles.map((p) => (
              <SelectItem key={p} value={p}>
                {p}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <Select value={promptFilter} onValueChange={setPromptFilter}>
          <SelectTrigger className="h-9 w-40 rounded-sm font-mono text-xs">
            <SelectValue placeholder="Prompt" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">Todos prompts</SelectItem>
            {availablePrompts.map((pr) => (
              <SelectItem key={pr} value={pr}>
                {pr}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        <div className="ml-auto flex flex-wrap rounded-sm border border-border p-1">
          {(["tps", "ttft", "ram", "cpu", "clock", "temp"] as const).map((m) => (
            <Button
              key={m}
              size="sm"
              variant={metric === m ? "default" : "ghost"}
              className="h-7 rounded-sm font-mono text-[10px] uppercase"
              onClick={() => setMetric(m)}
            >
              {m === "tps"
                ? "Tokens/s"
                : m === "ttft"
                  ? "TTFT"
                  : m === "ram"
                    ? "RAM pico"
                    : m === "cpu"
                      ? "CPU%"
                      : m === "clock"
                        ? "Clock"
                        : "Temp"}
            </Button>
          ))}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-px border border-border bg-border md:grid-cols-5">
        {[
          ["Execuções", String(kpis.runs)],
          ["Pico tok/s", kpis.tps ? kpis.tps.toFixed(1) : "—"],
          ["TTFT Mínimo", kpis.ttft ? `${kpis.ttft.toFixed(2)} s` : "—"],
          ["Células", String(aggregates.length)],
          ["Qualidade avaliada", `${kpis.evaluated}/${kpis.runs}`],
        ].map(([k, v]) => (
          <div key={k} className="bg-background px-5 py-4">
            <p className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">{k}</p>
            <p className="font-mono text-2xl font-light">{v}</p>
          </div>
        ))}
      </div>

      {/* Gráficos */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
          <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
              Throughput por perfil
            </span>
            <span className="font-mono text-[10px] uppercase text-muted-foreground">tok/s</span>
          </div>
          <BarChart data={byProfile} />
        </div>
        <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
          <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
              TTFT por perfil
            </span>
            <span className="font-mono text-[10px] uppercase text-muted-foreground">latência (s)</span>
          </div>
          <LineChart data={ttftSeries} />
        </div>
      </div>

      {/* Resumo por Modelo x Perfil (agregado no cliente, ponto de entrada do inspetor) */}
      <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
        <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
          <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
            Resumo por modelo × perfil
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                <th className="px-4 py-3">Modelo</th>
                {summaryProfiles.map((p) => (
                  <th key={p} className="px-4 py-3">
                    {p}
                  </th>
                ))}
                <th className="px-4 py-3 text-right">Inspecionar</th>
              </tr>
            </thead>
            <tbody>
              {matrixModels.map((model) => {
                const isSelected = inspectedModel === model.raw;
                return (
                  <tr
                    key={model.raw}
                    className={`border-b border-border/50 transition-colors ${
                      isSelected ? "bg-primary/10" : "hover:bg-secondary/20"
                    }`}
                  >
                    <td className="px-4 py-3 font-semibold text-foreground">{model.display}</td>
                    {summaryProfiles.map((profile) => {
                      const v = cellValue(model.raw, profile);
                      return (
                        <td key={profile} className="px-4 py-3">
                          <span className="inline-block min-w-12 rounded-sm border border-border bg-secondary/40 px-2 py-1 text-center font-mono text-muted-foreground">
                            {v == null
                              ? "—"
                              : metric === "ttft"
                                ? v.toFixed(2)
                                : metric === "ram" || metric === "clock" || metric === "temp"
                                  ? v.toFixed(0)
                                  : v.toFixed(1)}
                          </span>
                        </td>
                      );
                    })}
                    <td className="px-4 py-3 text-right">
                      <Button
                        size="sm"
                        variant={isSelected ? "default" : "outline"}
                        className="h-7 gap-1.5 rounded-sm font-mono text-[11px] uppercase tracking-wider"
                        onClick={() => {
                          if (isSelected) {
                            setInspectedModel(null);
                          } else {
                            setInspectedModel(model.raw);
                            setTimeout(() => {
                              document.getElementById("detalhes-respostas-section")?.scrollIntoView({ behavior: "smooth" });
                            }, 100);
                          }
                        }}
                        title={`Visualizar prompts e respostas de ${model.display}`}
                      >
                        <Eye className="h-3.5 w-3.5" />
                        <span>{isSelected ? "Ocultar" : "Ver Respostas"}</span>
                      </Button>
                    </td>
                  </tr>
                );
              })}
              {matrixModels.length === 0 && (
                <tr>
                  <td colSpan={99} className="px-4 py-10 text-center text-muted-foreground font-mono">
                    Sem execuções para montar o resumo.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* T008 — Matriz Comparativa (US-20c), backend-driven, com Pareto marcado */}
      <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
        <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
          <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
            Matriz comparativa (Pareto)
          </span>
          <span className="font-mono text-[10px] uppercase text-muted-foreground">
            {matrix?.pareto_axes?.length ? `eixos: ${matrix.pareto_axes.join(", ")}` : ""}
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                <th className="px-4 py-3">Modelo</th>
                <th className="px-4 py-3">Perfil</th>
                <th className="px-4 py-3">Latência (mediana)</th>
                <th className="px-4 py-3">
                  {matrix?.cells?.some((c) => c.quality_source === "acuracia") ? "Qualidade (acurácia)" : "Qualidade"}
                </th>
                <th className="px-4 py-3">RAM pico</th>
                <th className="px-4 py-3">Pareto</th>
              </tr>
            </thead>
            <tbody>
              {(matrix?.cells || []).map((cell) => (
                <tr
                  key={`${cell.model_id}-${cell.hardware_profile_id}`}
                  className={`border-b border-border/50 ${cell.pareto_optimal ? "bg-primary/5" : ""}`}
                >
                  <td className="px-4 py-3 font-semibold text-foreground">
                    {modelDisplayMap.get(cell.model_name) || cell.model_name}
                  </td>
                  <td className="px-4 py-3 text-muted-foreground">{cell.hardware_profile_name}</td>
                  <td className="px-4 py-3">
                    {cell.status === "sem_dados" ? (
                      <span className="text-muted-foreground/70">sem dados</span>
                    ) : (
                      <MetricValue value={cell.latency_seconds_median} unit="s" digits={2} />
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {cell.status === "sem_dados" ? (
                      <span className="text-muted-foreground/70">sem dados</span>
                    ) : (
                      <MetricValue value={cell.quality_score_mean != null ? cell.quality_score_mean * 100 : null} unit="%" digits={cell.quality_source === "acuracia" ? 1 : 0} />
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {cell.status === "sem_dados" ? (
                      <span className="text-muted-foreground/70">sem dados</span>
                    ) : (
                      <MetricValue value={cell.resource_peak_ram_mb} unit="MB" digits={0} />
                    )}
                  </td>
                  <td className="px-4 py-3">
                    {cell.pareto_optimal === true && (
                      <Badge variant="outline" className="gap-1 border-primary bg-primary/15 font-mono text-[10px] font-bold uppercase text-primary">
                        <Trophy className="h-3 w-3" /> Pareto-ótimo
                      </Badge>
                    )}
                    {cell.pareto_optimal === false && <span className="text-muted-foreground/70">—</span>}
                    {cell.pareto_optimal === null && <span className="text-muted-foreground/50">n/d</span>}
                  </td>
                </tr>
              ))}
              {(!matrix || matrix.cells.length === 0) && (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-muted-foreground font-mono">
                    Sem combinações modelo × perfil registradas ainda.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Seção Expandida In-Page de Detalhamento de Respostas */}
      <div id="detalhes-respostas-section" className="space-y-4 pt-2">
        {inspectedModel ? (
          <motion.div
            initial={{ opacity: 0, y: 15 }}
            animate={{ opacity: 1, y: 0 }}
            className="overflow-hidden rounded-sm border-2 border-border bg-card shadow-md font-mono"
          >
            <div className="flex flex-col gap-4 border-b-2 border-border bg-muted/40 p-5 sm:flex-row sm:items-center sm:justify-between">
              <div>
                <h2 className="flex items-center gap-2.5 text-lg font-bold text-foreground">
                  <TerminalSquare className="h-5 w-5 text-primary" />
                  RESPOSTAS GERADAS: {modelDisplayMap.get(inspectedModel) || inspectedModel}
                </h2>
                <p className="mt-1 text-xs uppercase tracking-wider text-muted-foreground">
                  {inspectedExecutions.length} execução(ões) registradas com telemetria completa
                </p>
              </div>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setInspectedModel(null)}
                className="h-8 rounded-sm font-mono text-xs uppercase tracking-wider text-muted-foreground hover:text-foreground"
              >
                Fechar Painel
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-3 border-b border-border bg-secondary/20 p-4">
              <span className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                <Filter className="h-3.5 w-3.5" /> Filtrar Respostas:
              </span>

              <Select value={promptFilter} onValueChange={setPromptFilter}>
                <SelectTrigger className="h-8 w-44 rounded-sm bg-background font-mono text-xs">
                  <SelectValue placeholder="Prompt" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">Todos prompts</SelectItem>
                  {availablePrompts.map((pr) => (
                    <SelectItem key={pr} value={pr}>
                      {pr}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>

              <Select value={profileFilter} onValueChange={setProfileFilter}>
                <SelectTrigger className="h-8 w-44 rounded-sm bg-background font-mono text-xs">
                  <SelectValue placeholder="Perfil de Hardware" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">Todos perfis</SelectItem>
                  {availableProfiles.map((p) => (
                    <SelectItem key={p} value={p}>
                      {p}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            <div className="p-6 space-y-6 max-h-[900px] overflow-y-auto">
              {inspectedExecutions.length === 0 ? (
                <div className="rounded-sm border-2 border-dashed border-border py-16 text-center text-xs text-muted-foreground">
                  Nenhuma resposta encontrada para os filtros selecionados.
                </div>
              ) : (
                inspectedExecutions.map((ex, idx) => {
                  const promptInfo = promptMap.get(ex.prompt_label || "");
                  const isCompleted = ex.status === "COMPLETED";
                  const isFailed = ex.status === "FAILED";
                  const ttftS = ex.latency_metrics?.ttft_ms != null ? ex.latency_metrics.ttft_ms / 1000 : null;

                  return (
                    <div
                      key={ex.execution_id || idx}
                      className="rounded-sm border border-border bg-background p-5 shadow-sm space-y-4 transition-all hover:border-primary/40"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border/60 pb-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold text-sm text-foreground">{ex.prompt_label || "Prompt"}</span>
                          {ex.hardware_profile?.name && (
                            <Badge variant="outline" className="font-mono text-[10px] uppercase bg-secondary/50">
                              <Cpu className="h-3 w-3 mr-1 text-primary" />
                              {ex.hardware_profile.name}
                            </Badge>
                          )}
                          {ex.attempt_number !== undefined && (
                            <span className="text-[10px] text-muted-foreground uppercase bg-muted px-2 py-0.5 rounded-sm">
                              Repetição #{ex.attempt_number}
                            </span>
                          )}
                        </div>

                        <div className="flex items-center gap-2">
                          {ex.is_cold_start !== null && ex.is_cold_start !== undefined && (
                            <Badge variant="secondary" className="font-mono text-[10px] uppercase font-bold flex items-center gap-1">
                              {ex.is_cold_start ? (
                                <>
                                  <Snowflake className="h-3 w-3 text-cyan-500" /> Cold Start
                                </>
                              ) : (
                                <>
                                  <Flame className="h-3 w-3 text-amber-500" /> Warm
                                </>
                              )}
                            </Badge>
                          )}
                          <Badge
                            variant={isCompleted ? "default" : isFailed ? "destructive" : "outline"}
                            className={`font-mono text-[10px] uppercase font-bold ${
                              isCompleted ? "bg-emerald-500/10 text-emerald-500 border-emerald-500/20" : ""
                            }`}
                          >
                            {ex.status}
                          </Badge>
                        </div>
                      </div>

                      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                        <div className="space-y-3">
                          <div className="space-y-1">
                            <span className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground flex items-center gap-1.5">
                              <HelpCircle className="h-3.5 w-3.5 text-primary" /> Pergunta / Instrução
                            </span>
                            <div className="text-xs bg-muted/30 p-3.5 rounded-sm border border-border whitespace-pre-wrap leading-relaxed text-foreground min-h-[70px]">
                              {promptInfo?.text || ex.prompt_label || "Conteúdo não disponível"}
                            </div>
                          </div>

                          {promptInfo?.type === "MULTIMODAL" && promptInfo?.image_base64 && (
                          <div className="space-y-1">
                            <span className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground flex items-center gap-1.5">
                              🖼️ Imagem do Prompt
                            </span>

                            <div className="bg-muted/30 p-3.5 rounded-sm border border-border flex justify-center">
                              <img
                                src={`data:image/${promptInfo.image_format?.toLowerCase() || "png"};base64,${promptInfo.image_base64}`}
                                alt="Imagem utilizada no prompt multimodal"
                                className="max-w-full max-h-64 rounded-sm object-contain"
                              />
                            </div>
                          </div>
                          )}

                          <div className="space-y-1">
                            <span className="text-[10px] font-bold uppercase tracking-widest text-emerald-500 font-bold flex items-center gap-1.5">
                              <FileCheck className="h-3.5 w-3.5" /> Gabarito Esperado (Ground-Truth)
                            </span>
                            <div className="text-xs bg-emerald-500/10 border border-emerald-500/20 text-emerald-950 dark:text-emerald-300 p-3.5 rounded-sm whitespace-pre-wrap leading-relaxed min-h-[60px]">
                              {promptInfo?.expected_response || "—"}
                            </div>
                          </div>
                        </div>

                        <div className="space-y-1 flex flex-col">
                          <span className="text-[10px] font-bold uppercase tracking-widest text-primary flex items-center gap-1.5">
                            <Sparkles className="h-3.5 w-3.5" /> Resposta do Modelo ({modelDisplayMap.get(baseModelName(ex.model_name)) || baseModelName(ex.model_name)})
                          </span>
                          <div className="flex-1 min-h-[140px]">
                            {ex.generated_response ? (
                              <pre className="h-full max-h-72 overflow-y-auto text-xs bg-card p-3.5 rounded-sm border border-border whitespace-pre-wrap leading-relaxed text-foreground font-mono">
                                {ex.generated_response}
                              </pre>
                            ) : (
                              <div className="h-full flex items-center justify-center text-xs text-muted-foreground p-4 rounded-sm border border-dashed border-border bg-muted/20 italic">
                                {ex.error || "Nenhum texto gerado."}
                              </div>
                            )}
                          </div>
                        </div>

                        {/* Avaliação de qualidade — caixa própria, sempre visível, mesmo
                            padrão das outras (US2, a pedido do usuário: antes só aparecia
                            num tooltip ao passar o mouse, difícil de achar/ler) */}
                        <div className="space-y-1 flex flex-col">
                          <span className="text-[10px] font-bold uppercase tracking-widest text-sky-500 flex items-center gap-1.5">
                            <CheckCircle2 className="h-3.5 w-3.5" /> Avaliação de Qualidade (Judge)
                            {ex.quality_evaluation && (
                              <Badge
                                variant="outline"
                                className="ml-auto border-sky-500/30 bg-sky-500/15 font-mono text-[10px] font-bold text-sky-700 dark:text-sky-400"
                              >
                                {((ex.quality_evaluation.score ?? 0) * 100).toFixed(0)}%
                              </Badge>
                            )}
                          </span>
                          <div className="flex-1 min-h-[140px]">
                            {ex.quality_evaluation ? (
                              <div className="h-full max-h-72 overflow-y-auto text-xs bg-sky-500/10 border border-sky-500/20 text-sky-950 dark:text-sky-300 p-3.5 rounded-sm whitespace-pre-wrap leading-relaxed">
                                {ex.quality_evaluation.rationale || "Sem justificativa registrada."}
                                {ex.quality_evaluation.judge_model && (
                                  <p className="mt-2 text-[10px] uppercase tracking-wider text-sky-950/60 dark:text-sky-300/60">
                                    {ex.quality_evaluation.judge_model}
                                    {ex.quality_evaluation.evaluated_at
                                      ? ` · ${new Date(ex.quality_evaluation.evaluated_at).toLocaleString("pt-BR")}`
                                      : ""}
                                  </p>
                                )}
                              </div>
                            ) : (
                              <div className="h-full flex items-center justify-center text-xs text-muted-foreground p-4 rounded-sm border border-dashed border-border bg-muted/20 italic text-center">
                                Ainda não avaliada. Use o botão &ldquo;Avaliar Qualidade&rdquo; no topo da página.
                              </div>
                            )}
                          </div>
                        </div>
                      </div>

                      {/* T006/T007 — métricas reais por execução, indisponibilidade explícita */}
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-border/60 text-xs bg-muted/10 p-2.5 rounded-sm">
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Clock className="h-3.5 w-3.5 text-primary" />
                          <span>TTFT:</span>
                          <MetricValue value={ttftS} unit="s" digits={2} />
                        </div>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Zap className="h-3.5 w-3.5 text-primary" />
                          <span>Throughput:</span>
                          <MetricValue value={ex.latency_metrics?.tokens_per_second ?? null} unit="tok/s" digits={1} />
                        </div>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <MemoryStick className="h-3.5 w-3.5 text-primary" />
                          <span>RAM pico:</span>
                          <MetricValue value={ex.resource_metrics?.peak_ram_mb ?? null} unit="MB" digits={0} />
                        </div>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Gauge className="h-3.5 w-3.5 text-primary" />
                          <span>CPU:</span>
                          <MetricValue value={ex.resource_metrics?.avg_cpu_percent ?? null} unit="%" digits={0} />
                        </div>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Thermometer className="h-3.5 w-3.5 text-primary" />
                          <span>Clock:</span>
                          <MetricValue value={ex.resource_metrics?.avg_cpu_freq_mhz ?? null} unit="MHz" digits={0} />
                        </div>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Thermometer className="h-3.5 w-3.5 text-primary" />
                          <span>Temp:</span>
                          <MetricValue value={ex.resource_metrics?.avg_temperature_celsius ?? null} unit="°C" digits={0} />
                        </div>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Layers className="h-3.5 w-3.5 text-primary" />
                          <span>Tokens:</span>
                          <strong className="text-foreground font-mono">{ex.generated_tokens ?? "—"}</strong>
                        </div>
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </motion.div>
        ) : (
          <div className="rounded-sm border-2 border-dashed border-border bg-card/50 p-8 text-center font-mono">
            <Eye className="mx-auto h-8 w-8 text-muted-foreground/60 mb-2" />
            <p className="text-sm font-semibold text-foreground">Inspeção Detalhada de Respostas & Telemetria</p>
            <p className="mt-1 text-xs text-muted-foreground">
              Clique em &ldquo;Ver Respostas&rdquo; na tabela acima para expandir e examinar todas as instruções, gabaritos e textos gerados por qualquer modelo SLM.
            </p>
          </div>
        )}
      </div>
    </motion.div>
  );
}
