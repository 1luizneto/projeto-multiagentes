"use client";

import { useEffect, useMemo, useState, useCallback } from "react";
import { motion } from "framer-motion";
import {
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
} from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { fetchAPI } from "@/lib/api";
import { formatModelDisplayName } from "@/lib/utils";

type ExecutionRow = {
  id: string;
  benchmark?: string;
  status: string;
  model?: string;
  model_name?: string;
  hardware_profile?: number | null;
  hardware_profile_name?: string | null;
  prompt?: string;
  prompt_label?: string;
  attempt_number?: number;
  generated_response?: string | null;
  response_time?: number | null;
  generated_tokens?: number | null;
  metrics?: Record<string, unknown>;
  error?: string | null;
  detailed_log?: string | null;
  is_cold_start?: boolean | null;
  created_at?: string;
  quality_evaluation?: {
    score?: number;
    rationale?: string;
    judge_model?: string;
    evaluated_at?: string;
  };
};

type BenchmarkItem = {
  id: string;
  name: string;
  status: string;
};

type SlmModelItem = {
  id: string;
  name: string;
  tag: string;
};

type PromptItem = {
  id: string;
  label: string;
  text: string;
  expected_response?: string | null;
};

type Agg = {
  modelRaw: string;
  modelDisplay: string;
  profile: string;
  prompt: string;
  tps: number | null;
  ttft: number | null;
  ram: number | null;
  n: number;
  response: string;
};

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

export default function ResultadosPage() {
  const [benchmarks, setBenchmarks] = useState<BenchmarkItem[]>([]);
  const [modelsList, setModelsList] = useState<SlmModelItem[]>([]);
  const [promptsList, setPromptsList] = useState<PromptItem[]>([]);
  const [executions, setExecutions] = useState<ExecutionRow[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Filters
  const [benchmarkFilter, setBenchmarkFilter] = useState("ALL");
  const [modelFilter, setModelFilter] = useState("ALL");
  const [profileFilter, setProfileFilter] = useState("ALL");
  const [promptFilter, setPromptFilter] = useState("ALL");
  const [metric, setMetric] = useState<"tps" | "ttft" | "ram">("tps");

  // Inspect Modal State
  const [inspectedModel, setInspectedModel] = useState<string | null>(null);

  // Map of model name / ID to formatted display name with tag
  const modelDisplayMap = useMemo(() => {
    const map = new Map<string, string>();
    for (const m of modelsList) {
      const formatted = formatModelDisplayName(m.name, m.tag);
      map.set(m.name, formatted);
      map.set(m.id, formatted);
    }
    return map;
  }, [modelsList]);

  // Prompt lookup map
  const promptMap = useMemo(() => {
    const map = new Map<string, PromptItem>();
    for (const p of promptsList) {
      map.set(p.id, p);
      map.set(p.label, p);
    }
    return map;
  }, [promptsList]);

  const loadDependencies = async () => {
    try {
      const [benchData, modelsData, promptsData] = await Promise.all([
        fetchAPI("/benchmarks/benchmarks/").catch(() => []),
        fetchAPI("/benchmarks/modelos/").catch(() => []),
        fetchAPI("/benchmarks/prompts/").catch(() => []),
      ]);
      if (Array.isArray(benchData)) setBenchmarks(benchData);
      if (Array.isArray(modelsData)) setModelsList(modelsData);
      if (Array.isArray(promptsData)) setPromptsList(promptsData);
    } catch (err) {
      console.error("Erro ao carregar metadados:", err);
    }
  };

  const loadExecutions = useCallback(async (benchmarkId: string) => {
    try {
      setIsLoading(true);
      const url =
        benchmarkId && benchmarkId !== "ALL"
          ? `/benchmarks/execucoes/?benchmark=${benchmarkId}`
          : "/benchmarks/execucoes/";
      const data = await fetchAPI(url);
      setExecutions(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error("Erro ao carregar execuções:", err);
      setExecutions([]);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDependencies();
  }, []);

  useEffect(() => {
    loadExecutions(benchmarkFilter);
  }, [benchmarkFilter, loadExecutions]);

  // Available filter options based on currently loaded executions
  const availableModels = useMemo(() => {
    const rawNames = [...new Set(executions.map((e) => e.model_name).filter(Boolean))] as string[];
    return rawNames.map((name) => ({
      raw: name,
      display: modelDisplayMap.get(name) || name,
    }));
  }, [executions, modelDisplayMap]);

  const availableProfiles = useMemo(() => {
    return [...new Set(executions.map((e) => e.hardware_profile_name).filter(Boolean))] as string[];
  }, [executions]);

  const availablePrompts = useMemo(() => {
    return [...new Set(executions.map((e) => e.prompt_label).filter(Boolean))] as string[];
  }, [executions]);

  // Filtered Executions
  const filtered = useMemo(() => {
    return executions.filter((e) => {
      if (modelFilter !== "ALL" && e.model_name !== modelFilter) return false;
      if (profileFilter !== "ALL" && e.hardware_profile_name !== profileFilter) return false;
      if (promptFilter !== "ALL" && e.prompt_label !== promptFilter) return false;
      return true;
    });
  }, [executions, modelFilter, profileFilter, promptFilter]);

  // Aggregates for matrix and charts
  const aggregates: Agg[] = useMemo(() => {
    const map = new Map<string, ExecutionRow[]>();
    for (const e of filtered) {
      const key = `${e.model_name}|${e.hardware_profile_name}|${e.prompt_label}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(e);
    }
    return [...map.entries()].map(([key, rows]) => {
      const [modelRaw, profile, prompt] = key.split("|");
      const tps = rows
        .filter((r) => r.generated_tokens && r.response_time)
        .map((r) => (r.generated_tokens as number) / (r.response_time as number));
      const ttft = rows.filter((r) => r.response_time).map((r) => r.response_time as number);
      const ram = rows
        .map((r) => Number(r.metrics?.ram_peak_gb ?? r.metrics?.ram_gb ?? NaN))
        .filter((n) => !Number.isNaN(n));
      const response = rows.find((r) => r.generated_response)?.generated_response || "";
      const modelDisplay = modelDisplayMap.get(modelRaw) || modelRaw;

      return {
        modelRaw: modelRaw === "undefined" ? "—" : modelRaw,
        modelDisplay: modelDisplay === "undefined" ? "—" : modelDisplay,
        profile: profile === "undefined" || profile === "null" ? "—" : profile,
        prompt: prompt === "undefined" ? "—" : prompt,
        tps: mean(tps),
        ttft: mean(ttft),
        ram: mean(ram),
        n: rows.length,
        response,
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

  const matrixProfiles = useMemo(() => {
    return [...new Set(aggregates.map((a) => a.profile))];
  }, [aggregates]);

  const byProfile = useMemo(() => {
    return matrixProfiles.map((profile) => {
      const rows = aggregates.filter((a) => a.profile === profile && a.tps != null);
      return { label: profile, value: mean(rows.map((r) => r.tps as number)) ?? 0 };
    });
  }, [matrixProfiles, aggregates]);

  const ttftSeries = useMemo(() => {
    return matrixProfiles.map((profile) => {
      const rows = aggregates.filter((a) => a.profile === profile && a.ttft != null);
      return { label: profile, value: mean(rows.map((r) => r.ttft as number)) ?? 0 };
    });
  }, [matrixProfiles, aggregates]);

  const pareto = useMemo(() => {
    const pts = aggregates.filter((a) => a.tps != null && a.ttft != null);
    return new Set(
      pts
        .filter(
          (p) =>
            !pts.some(
              (o) =>
                o !== p &&
                (o.tps as number) >= (p.tps as number) &&
                (o.ttft as number) <= (p.ttft as number) &&
                ((o.tps as number) > (p.tps as number) || (o.ttft as number) < (p.ttft as number))
            )
        )
        .map((p) => `${p.modelRaw}|${p.profile}`)
    );
  }, [aggregates]);

  const kpis = useMemo(() => {
    return {
      runs: filtered.length,
      tps: mean(aggregates.map((a) => a.tps).filter((n): n is number => n != null)),
      ttft: mean(aggregates.map((a) => a.ttft).filter((n): n is number => n != null)),
      oom: filtered.filter(
        (e) => e.status === "FAILED" && /oom/i.test(String(e.generated_response || e.error || ""))
      ).length,
    };
  }, [filtered, aggregates]);

  // Model inspector executions
  const inspectedExecutions = useMemo(() => {
    if (!inspectedModel) return [];
    return filtered.filter((e) => e.model_name === inspectedModel);
  }, [filtered, inspectedModel]);

  const exportJson = () =>
    downloadBlob("resultados.json", JSON.stringify(aggregates, null, 2), "application/json");

  const exportCsv = () => {
    const header = "model,profile,prompt,tok_s,ttft_s,ram_gb,n\n";
    const body = aggregates
      .map((a) => [a.modelDisplay, a.profile, a.prompt, a.tps ?? "", a.ttft ?? "", a.ram ?? "", a.n].join(","))
      .join("\n");
    downloadBlob("resultados.csv", header + body, "text/csv");
  };

  const cellValue = (modelRaw: string, profile: string) => {
    const rows = aggregates.filter((a) => a.modelRaw === modelRaw && a.profile === profile);
    const v =
      metric === "tps"
        ? mean(rows.map((r) => r.tps).filter((n): n is number => n != null))
        : metric === "ttft"
          ? mean(rows.map((r) => r.ttft).filter((n): n is number => n != null))
          : mean(rows.map((r) => r.ram).filter((n): n is number => n != null));
    return v;
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-7xl space-y-8 p-6 md:p-12"
    >
      <header className="flex flex-col gap-4 border-b-2 border-border pb-6 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
            <BarChart3 className="h-8 w-8 text-primary" />
            RESULTADOS
          </h1>
          <p className="mt-1 max-w-xl font-mono text-sm uppercase tracking-wider text-muted-foreground">
            Matriz comparativa, gráficos e trade-offs
          </p>
        </div>
        <div className="flex gap-2">
          <Button
            variant="outline"
            onClick={exportCsv}
            className="rounded-sm font-mono text-xs uppercase tracking-wider"
          >
            <Download className="mr-2 h-3.5 w-3.5" /> CSV
          </Button>
          <Button
            variant="outline"
            onClick={exportJson}
            className="rounded-sm font-mono text-xs uppercase tracking-wider"
          >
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

        {/* Filtro por Benchmark */}
        <Select value={benchmarkFilter} onValueChange={setBenchmarkFilter}>
          <SelectTrigger className="h-9 w-48 rounded-sm font-mono text-xs">
            <SelectValue placeholder="Benchmark" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">Todos benchmarks</SelectItem>
            {benchmarks.map((b) => (
              <SelectItem key={b.id} value={b.id}>
                {b.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>

        {/* Filtro por Modelo */}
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

        {/* Filtro por Perfil */}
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

        {/* Filtro por Prompt */}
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

        {/* Seletor de Métrica */}
        <div className="ml-auto flex rounded-sm border border-border p-1">
          {(["tps", "ttft", "ram"] as const).map((m) => (
            <Button
              key={m}
              size="sm"
              variant={metric === m ? "default" : "ghost"}
              className="h-7 rounded-sm font-mono text-[10px] uppercase"
              onClick={() => setMetric(m)}
            >
              {m === "tps" ? "Tokens/s" : m === "ttft" ? "TTFT" : "RAM pico"}
            </Button>
          ))}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-px border border-border bg-border md:grid-cols-4">
        {[
          ["Execuções", String(kpis.runs)],
          ["Melhor tok/s", kpis.tps ? kpis.tps.toFixed(1) : "—"],
          ["Menor TTFT", kpis.ttft ? `${kpis.ttft.toFixed(2)} s` : "—"],
          ["Células", String(aggregates.length)],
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
            <span className="font-mono text-[10px] uppercase text-muted-foreground">menor é melhor</span>
          </div>
          <LineChart data={ttftSeries} />
        </div>
      </div>

      {/* Matriz Modelo x Perfil */}
      <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
        <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
          <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
            Matriz modelo × perfil
          </span>
          <span className="font-mono text-[10px] uppercase text-muted-foreground">
            fronteira de pareto marcada
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                <th className="px-4 py-3">Modelo</th>
                {matrixProfiles.map((p) => (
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
                    <td className="px-4 py-3 font-semibold text-foreground">
                      {model.display}
                    </td>
                    {matrixProfiles.map((profile) => {
                      const v = cellValue(model.raw, profile);
                      const onFront = pareto.has(`${model.raw}|${profile}`);
                      return (
                        <td key={profile} className="px-4 py-3">
                          <span
                            className={`inline-block min-w-12 rounded-sm border px-2 py-1 text-center font-mono ${
                              onFront
                                ? "border-primary bg-primary/15 font-bold text-primary"
                                : "border-border bg-secondary/40 text-muted-foreground"
                            }`}
                          >
                            {v == null ? "—" : metric === "ttft" ? v.toFixed(2) : v.toFixed(1)}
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
                            // Scroll suave para a seção
                            setTimeout(() => {
                              document
                                .getElementById("detalhes-respostas-section")
                                ?.scrollIntoView({ behavior: "smooth" });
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
                    {isLoading ? "Carregando execuções..." : "Sem execuções para montar a matriz."}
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
            {/* Header da Seção */}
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

            {/* Subfiltros do Inspetor */}
            <div className="flex flex-wrap items-center gap-3 border-b border-border bg-secondary/20 p-4">
              <span className="flex items-center gap-1.5 text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                <Filter className="h-3.5 w-3.5" /> Filtrar Respostas:
              </span>

              {/* Filtro de Prompt Interno */}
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

              {/* Filtro de Perfil Interno */}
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

              {/* Filtro de Benchmark Interno */}
              <Select value={benchmarkFilter} onValueChange={setBenchmarkFilter}>
                <SelectTrigger className="h-8 w-48 rounded-sm bg-background font-mono text-xs">
                  <SelectValue placeholder="Benchmark" />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="ALL">Todos benchmarks</SelectItem>
                  {benchmarks.map((b) => (
                    <SelectItem key={b.id} value={b.id}>
                      {b.name}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>

            {/* Lista de Execuções e Respostas */}
            <div className="p-6 space-y-6 max-h-[900px] overflow-y-auto">
              {inspectedExecutions.length === 0 ? (
                <div className="rounded-sm border-2 border-dashed border-border py-16 text-center text-xs text-muted-foreground">
                  Nenhuma resposta encontrada para os filtros selecionados.
                </div>
              ) : (
                inspectedExecutions.map((ex, idx) => {
                  const promptInfo =
                    promptMap.get(ex.prompt || "") || promptMap.get(ex.prompt_label || "");
                  const isCompleted = ex.status === "COMPLETED";
                  const isFailed = ex.status === "FAILED";
                  const tps =
                    ex.generated_tokens && ex.response_time
                      ? (ex.generated_tokens / ex.response_time).toFixed(1)
                      : null;

                  return (
                    <div
                      key={ex.id || idx}
                      className="rounded-sm border border-border bg-background p-5 shadow-sm space-y-4 transition-all hover:border-primary/40"
                    >
                      {/* Barra Superior do Card */}
                      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border/60 pb-3">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-bold text-sm text-foreground">
                            {ex.prompt_label || "Prompt"}
                          </span>
                          {ex.hardware_profile_name && (
                            <Badge variant="outline" className="font-mono text-[10px] uppercase bg-secondary/50">
                              <Cpu className="h-3 w-3 mr-1 text-primary" />
                              {ex.hardware_profile_name}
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
                            <Badge
                              variant="secondary"
                              className="font-mono text-[10px] uppercase font-bold flex items-center gap-1"
                            >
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

                      {/* Blocos de Instrução, Gabarito e Resposta */}
                      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                        {/* Pergunta e Gabarito */}
                        <div className="space-y-3">
                          <div className="space-y-1">
                            <span className="text-[10px] font-bold uppercase tracking-widest text-muted-foreground flex items-center gap-1.5">
                              <HelpCircle className="h-3.5 w-3.5 text-primary" /> Pergunta / Instrução
                            </span>
                            <div className="text-xs bg-muted/30 p-3.5 rounded-sm border border-border whitespace-pre-wrap leading-relaxed text-foreground min-h-[70px]">
                              {promptInfo?.text || ex.prompt_label || "Conteúdo não disponível"}
                            </div>
                          </div>

                          <div className="space-y-1">
                            <span className="text-[10px] font-bold uppercase tracking-widest text-emerald-500 font-bold flex items-center gap-1.5">
                              <FileCheck className="h-3.5 w-3.5" /> Gabarito Esperado (Ground-Truth)
                            </span>
                            <div className="text-xs bg-emerald-500/10 border border-emerald-500/20 text-emerald-950 dark:text-emerald-300 p-3.5 rounded-sm whitespace-pre-wrap leading-relaxed min-h-[60px]">
                              {promptInfo?.expected_response || "—"}
                            </div>
                          </div>
                        </div>

                        {/* Resposta do Modelo */}
                        <div className="space-y-1 flex flex-col">
                          <span className="text-[10px] font-bold uppercase tracking-widest text-primary flex items-center gap-1.5">
                            <Sparkles className="h-3.5 w-3.5" /> Resposta do Modelo ({modelDisplayMap.get(ex.model_name || "") || ex.model_name})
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
                      </div>

                      {/* Métricas de Inferência na base do Card */}
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-3 border-t border-border/60 text-xs bg-muted/10 p-2.5 rounded-sm">
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Clock className="h-3.5 w-3.5 text-primary" />
                          <span>Tempo Total:</span>
                          <strong className="text-foreground font-mono">
                            {ex.response_time ? `${ex.response_time.toFixed(2)}s` : "—"}
                          </strong>
                        </div>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Zap className="h-3.5 w-3.5 text-primary" />
                          <span>Throughput:</span>
                          <strong className="text-foreground font-mono">{tps ? `${tps} tok/s` : "—"}</strong>
                        </div>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          <Layers className="h-3.5 w-3.5 text-primary" />
                          <span>Tokens:</span>
                          <strong className="text-foreground font-mono">
                            {ex.generated_tokens ?? "—"}
                          </strong>
                        </div>
                        {ex.quality_evaluation && (
                          <div className="flex items-center gap-1.5 text-muted-foreground">
                            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                            <span>Qualidade (Judge):</span>
                            <strong className="text-foreground font-mono">
                              {(ex.quality_evaluation.score ?? 0) * 100}%
                            </strong>
                          </div>
                        )}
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
            <p className="text-sm font-semibold text-foreground">
              Inspeção Detalhada de Respostas & Telemetria
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              Clique em &ldquo;Ver Respostas&rdquo; na tabela acima para expandir e examinar todas as instruções, gabaritos e textos gerados por qualquer modelo SLM.
            </p>
          </div>
        )}
      </div>
    </motion.div>
  );
}

