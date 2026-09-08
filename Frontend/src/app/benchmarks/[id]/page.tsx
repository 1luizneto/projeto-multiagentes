"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter, useParams } from "next/navigation";
import Link from "next/link";
import {
  ArrowLeft,
  Activity,
  Trash2,
  Cpu,
  BrainCircuit,
  Target,
  CheckCircle2,
  BarChart,
  Loader2,
  FileText,
  ImageIcon,
  MessageSquare,
  Sparkles,
  ArrowRight,
} from "lucide-react";
import { motion } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { fetchAPI } from "@/lib/api";
import { formatModelDisplayName } from "@/lib/utils";

type ExecutionRow = {
  id: string;
  status: string;
  model_name?: string;
  hardware_profile_name?: string;
  prompt_label?: string;
  generated_response?: string | null;
  response_time?: number | null;
  generated_tokens?: number | null;
  error?: string | null;
  detailed_log?: string | null;
  attempt_number?: number;
  created_at?: string;
  metrics?: Record<string, unknown>;
  peak_ram_mb?: number | null;
};

type PromptConfig = {
  id?: string;
  label: string;
  text: string;
  type?: "TEXT" | "MULTIMODAL";
  expected_response?: string | null;
};

type BenchmarkConfigDetail = {
  id: string;
  name: string;
  status: string;
  number_of_executions?: number;
  slm_models?: Array<{ id: string; name: string; tag?: string } | string>;
  hardware_profiles?: Array<{ id: number; name: string; vcpus?: number; ram_display?: string } | number>;
  prompts?: PromptConfig[];
  generation_parameters?: unknown;
};

function formatLogLine(ex: ExecutionRow) {
  const stamp = ex.created_at
    ? new Date(ex.created_at).toLocaleTimeString("pt-BR", { hour12: false })
    : "--:--:--";
  if (ex.detailed_log) return `${stamp} ${ex.detailed_log}`;
  if (ex.error) return `${stamp} [${ex.status}] ${ex.model_name ?? "model"} · ${ex.error}`;
  if (ex.status === "RUNNING") return `${stamp} [${ex.hardware_profile_name ?? "perfil"}] ${ex.model_name ?? "model"} · inferência em andamento`;
  if (ex.status === "PENDING") return `${stamp} aguardando célula ${ex.prompt_label ?? ""} #${ex.attempt_number ?? 0}`;
  if (ex.status === "COMPLETED") {
    const tps =
      ex.generated_tokens && ex.response_time
        ? (ex.generated_tokens / ex.response_time).toFixed(1)
        : "—";
    return `${stamp} [${ex.hardware_profile_name ?? "perfil"}] ${ex.model_name ?? "model"} · ${tps} tok/s · ttft ${ex.response_time ? `${(ex.response_time * 1000).toFixed(0)}ms` : "—"}`;
  }
  return `${stamp} ${ex.status} ${ex.model_name ?? ""}`;
}

export default function BenchmarkDetailsPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const id = params?.id;

  const [config, setConfig] = useState<BenchmarkConfigDetail | null>(null);
  const [modelsMap, setModelsMap] = useState<Record<string, { name: string; tag: string }>>({});
  const [hardwareMap, setHardwareMap] = useState<Record<string, string>>({});
  const [resultados, setResultados] = useState<{
    analytics?: {
      throughput_tps?: { mean?: number; max?: number };
      latency_seconds?: { mean?: number };
      success_rate?: number;
    };
    cells?: {
      latency_seconds?: { median?: number; secondary?: { mean?: number } };
      throughput_tps?: { mean?: number };
    }[];
    avg_latency?: number;
    throughput?: number;
    success_rate?: number;
  } | null>(null);
  const [progresso, setProgresso] = useState<{
    percentage?: number;
    completed?: number;
    total?: number;
    total_executions?: number;
    skipped?: number;
    failed?: number;
    pending?: number;
    status?: string;
  } | null>(null);
  const [executions, setExecutions] = useState<ExecutionRow[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  const loadDependencies = async () => {
    try {
      const [models, hw] = await Promise.all([
        fetchAPI("/benchmarks/modelos/").catch(() => []),
        fetchAPI("/hardware-profiles/").catch(() => []),
      ]);
      if (Array.isArray(models)) {
        setModelsMap(
          models.reduce((acc, i) => ({ ...acc, [i.id]: { name: i.name, tag: i.tag }, [i.name]: { name: i.name, tag: i.tag } }), {})
        );
      }
      if (Array.isArray(hw)) {
        setHardwareMap(
          hw.reduce((acc, i) => ({ ...acc, [i.id]: i.name }), {})
        );
      }
    } catch {
      /* ignore */
    }
  };

  const loadData = async () => {
    if (!id) return;
    try {
      const configData = await fetchAPI(`/benchmarks/benchmarks/${id}/`);
      setConfig(configData);
      const [prog, cells] = await Promise.all([
        fetchAPI(`/benchmarks/benchmarks/${id}/progresso/`).catch(() => null),
        fetchAPI(`/benchmarks/execucoes/?benchmark=${id}`).catch(() => []),
      ]);
      if (prog) setProgresso(prog);
      if (Array.isArray(cells)) setExecutions(cells);

      if (configData.status === "COMPLETED") {
        try {
          const res = await fetchAPI(`/benchmarks/benchmarks/${id}/resultados/`);
          if (res) setResultados(res);
        } catch {
          /* ignore */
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
  }, [id]);

  useEffect(() => {
    if (!id || config?.status !== "RUNNING") return;
    const interval = setInterval(loadData, 2500);
    return () => clearInterval(interval);
  }, [id, config?.status]);

  const handleDelete = async () => {
    try {
      setIsDeleting(true);
      await fetchAPI(`/benchmarks/benchmarks/${id}/`, { method: "DELETE" });
      router.push("/benchmarks");
    } catch {
      alert("Erro ao excluir benchmark.");
    } finally {
      setIsDeleting(false);
      setConfirmDelete(false);
    }
  };

  const logs = useMemo(() => {
    const lines = [...executions]
      .sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)))
      .map(formatLogLine);
    if (config?.status === "RUNNING" && lines.length === 0) {
      return ["runner: sessão iniciada · aguardando primeira célula"];
    }
    return lines.slice(-24);
  }, [executions, config?.status]);

  const ranked = useMemo(() => {
    const map = new Map<string, { model: string; profile: string; tps: number[]; ttft: number[]; ram: number[]; oom: boolean }>();
    for (const ex of executions) {
      const modelObj = modelsMap[ex.model_name || ""];
      const displayModel = modelObj ? formatModelDisplayName(modelObj.name, modelObj.tag) : ex.model_name || "—";
      const key = `${displayModel}|${ex.hardware_profile_name}`;
      if (!map.has(key)) {
        map.set(key, {
          model: displayModel,
          profile: ex.hardware_profile_name || "—",
          tps: [],
          ttft: [],
          ram: [],
          oom: false,
        });
      }
      const row = map.get(key)!;
      if (ex.status === "FAILED" && /oom/i.test(ex.error || "")) row.oom = true;
      if (ex.response_time && ex.generated_tokens) row.tps.push(ex.generated_tokens / ex.response_time);
      if (ex.response_time) row.ttft.push(ex.response_time);
      const ramMb =
        typeof ex.peak_ram_mb === "number" && Number.isFinite(ex.peak_ram_mb)
          ? ex.peak_ram_mb
          : typeof ex.metrics?.peak_ram_mb === "number"
          ? ex.metrics.peak_ram_mb
          : null;
      const ram =
        ramMb != null
          ? ramMb / 1024
          : Number(ex.metrics?.ram_peak_gb ?? ex.metrics?.ram_gb ?? NaN);
      if (!Number.isNaN(ram)) row.ram.push(ram);
    }
    return [...map.values()]
      .map((r) => ({
        ...r,
        tpsAvg: r.tps.length ? r.tps.reduce((a, b) => a + b, 0) / r.tps.length : null,
        ttftAvg: r.ttft.length ? r.ttft.reduce((a, b) => a + b, 0) / r.ttft.length : null,
        ramAvg: r.ram.length ? r.ram.reduce((a, b) => a + b, 0) / r.ram.length : null,
      }))
      .sort((a, b) => (b.tpsAvg ?? -1) - (a.tpsAvg ?? -1));
  }, [executions, modelsMap]);

  if (isLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
      </div>
    );
  }
  if (!config) {
    return <div className="p-12 text-center font-mono">Benchmark não encontrado.</div>;
  }

  const isCompleted = config.status === "COMPLETED";
  const isRunning = config.status === "RUNNING";

  const modelNames = config.slm_models?.length
    ? config.slm_models
        .map((m: any) => {
          if (typeof m === "object" && m !== null) {
            return formatModelDisplayName(m.name, m.tag);
          }
          const found = modelsMap[m];
          return found ? formatModelDisplayName(found.name, found.tag) : String(m);
        })
        .join(" • ")
    : "—";

  const hwNames = config.hardware_profiles?.length
    ? config.hardware_profiles
        .map((h: any) => (typeof h === "object" && h !== null ? h.name : hardwareMap[h] || h))
        .join(" • ")
    : "—";

  const promptsList = config.prompts || [];

  const total = progresso?.total_executions || progresso?.total || 0;
  const currentProgressPct = progresso?.percentage ?? (total ? Math.round(((progresso?.completed || 0) / total) * 100) : 0);
  const analytics = resultados?.analytics;
  // O backend agrega latência/throughput POR CÉLULA (não mistura células), então
  // o headline é a média das células. Cai nos campos antigos se não houver células.
  const cells = resultados?.cells ?? [];
  const avg = (nums: number[]) =>
    nums.length ? nums.reduce((s, n) => s + n, 0) / nums.length : 0;
  const cellThroughputs = cells
    .map((c) => c.throughput_tps?.mean)
    .filter((n): n is number => typeof n === "number");
  const cellLatencies = cells
    .map((c) => c.latency_seconds?.secondary?.mean ?? c.latency_seconds?.median)
    .filter((n): n is number => typeof n === "number");
  const throughput = cellThroughputs.length
    ? avg(cellThroughputs)
    : analytics?.throughput_tps?.mean ?? resultados?.throughput ?? 0;
  const latency = cellLatencies.length
    ? avg(cellLatencies)
    : analytics?.latency_seconds?.mean ?? resultados?.avg_latency ?? 0;
  const success = analytics?.success_rate ?? resultados?.success_rate ?? 0;

  return (
    <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} className="mx-auto max-w-6xl space-y-6 p-6 md:p-12">
      <header className="flex flex-col items-start justify-between gap-6 sm:flex-row sm:items-center">
        <div>
          <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
            <BarChart className="h-8 w-8 text-primary" /> {config.name}
          </h1>
          <p className="mt-1 flex items-center gap-2 font-mono text-sm font-medium uppercase tracking-wider text-muted-foreground">
            {isCompleted ? (
              <span className="flex items-center gap-1 rounded-sm border border-green-500/20 bg-green-500/10 px-2 py-0.5 text-[10px] text-green-500">
                <CheckCircle2 className="h-3 w-3" /> DONE
              </span>
            ) : (
              <span className="flex items-center gap-1 rounded-sm border border-primary/20 bg-primary/10 px-2 py-0.5 text-[10px] text-primary">
                <Activity className="h-3 w-3 animate-pulse" /> {config.status}
              </span>
            )}
          </p>
        </div>
        <div className="flex items-center gap-2">
          {/* T022 (RNF-04) — atalho pra tela de análise completa, só
              quando o benchmark já terminou; a tela de execução/progresso
              continua sendo esta aqui. */}
          {isCompleted && (
            <Link href={`/resultados/${id}`}>
              <Button className="rounded-sm font-mono text-xs uppercase tracking-wider">
                Ver resultados completos <ArrowRight className="ml-2 h-3.5 w-3.5" />
              </Button>
            </Link>
          )}

          {/* AlertDialog para Confirmação de Exclusão */}
          <AlertDialog open={confirmDelete} onOpenChange={setConfirmDelete}>
            <AlertDialogTrigger asChild>
              <Button
                variant="outline"
                size="icon"
                className="rounded-sm border-2 border-destructive/50 text-destructive hover:bg-destructive hover:text-destructive-foreground shadow-sm"
                title="Excluir benchmark"
              >
                <Trash2 className="h-4 w-4" />
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent className="font-mono">
              <AlertDialogHeader>
                <AlertDialogTitle>Excluir este benchmark?</AlertDialogTitle>
                <AlertDialogDescription className="text-xs text-muted-foreground font-mono">
                  Essa ação removerá permanentemente a execução <strong className="text-foreground">{config.name}</strong> e todos os registros de telemetria associados.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel disabled={isDeleting} className="font-mono uppercase text-xs">
                  Cancelar
                </AlertDialogCancel>
                <AlertDialogAction
                  onClick={(e) => {
                    e.preventDefault();
                    handleDelete();
                  }}
                  disabled={isDeleting}
                  className="bg-destructive text-destructive-foreground hover:bg-destructive/90 font-mono uppercase text-xs"
                >
                  {isDeleting ? "Excluindo..." : "Sim, excluir benchmark"}
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>

          <Link href="/benchmarks">
            <Button variant="outline" size="icon" className="rounded-sm border-2 border-border shadow-sm hover:bg-secondary">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </header>

      {(isRunning || isCompleted) && (
        <div className="grid grid-cols-2 gap-px border border-border bg-border md:grid-cols-5">
          {[
            ["Progresso", `${currentProgressPct}%`],
            ["Concluídas", String(progresso?.completed ?? 0)],
            ["Pendentes", String(progresso?.pending ?? 0)],
            ["Falhas", String(progresso?.failed ?? 0)],
            ["Puladas", String(progresso?.skipped ?? 0)],
          ].map(([k, v]) => (
            <div key={k} className="bg-background px-4 py-3">
              <p className="font-mono text-[10px] uppercase tracking-widest text-muted-foreground">{k}</p>
              <p className="font-mono text-xl font-light">{v}</p>
            </div>
          ))}
        </div>
      )}

      {isRunning && (
        <div className="space-y-2">
          <div className="flex justify-between font-mono text-[10px] uppercase text-muted-foreground">
            <span>Células processadas</span>
            <span>
              {progresso?.completed ?? 0}/{total || "?"}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-sm border border-border bg-muted">
            <div className="h-full bg-primary transition-all duration-500" style={{ width: `${currentProgressPct}%` }} />
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Sys.Config com Modelos, Hardware e Prompts Utilizados */}
        <div className="flex flex-col overflow-hidden rounded-sm border-2 border-border bg-card shadow-sm">
          <div className="flex h-8 items-center justify-between border-b-2 border-border bg-muted/50 px-4">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">sys.config</span>
          </div>
          <div className="space-y-5 p-6 font-mono text-sm">
            <div className="space-y-1">
              <span className="flex items-center gap-1 text-[10px] uppercase text-muted-foreground">
                <Target className="h-3 w-3" /> Nome
              </span>
              <p className="font-bold text-foreground">{config.name}</p>
            </div>

            <div className="space-y-1">
              <span className="flex items-center gap-1 text-[10px] uppercase text-muted-foreground">
                <BrainCircuit className="h-3 w-3 text-primary" /> Modelos SLM
              </span>
              <span className="inline-block rounded-sm border border-border bg-secondary px-2.5 py-1 text-xs text-foreground font-semibold">
                {modelNames}
              </span>
            </div>

            <div className="space-y-1">
              <span className="flex items-center gap-1 text-[10px] uppercase text-muted-foreground">
                <Cpu className="h-3 w-3 text-primary" /> Hardware Edge
              </span>
              <span className="inline-block rounded-sm border border-border bg-secondary px-2.5 py-1 text-xs text-foreground font-semibold">
                {hwNames}
              </span>
            </div>

            {/* Lista de Prompts Utilizados */}
            <div className="space-y-2 pt-2 border-t border-border/50">
              <span className="flex items-center gap-1 text-[10px] uppercase text-muted-foreground font-bold tracking-wider">
                <MessageSquare className="h-3 w-3 text-primary" /> Prompts Utilizados ({promptsList.length})
              </span>
              <div className="space-y-1.5 max-h-48 overflow-y-auto pr-1">
                {promptsList.length === 0 ? (
                  <p className="text-xs text-muted-foreground italic">Nenhum prompt detalhado no registro.</p>
                ) : (
                  promptsList.map((p, idx) => (
                    <div
                      key={p.id || idx}
                      className="rounded-sm border border-border/60 bg-muted/20 p-2 text-xs space-y-1"
                    >
                      <div className="flex items-center justify-between font-bold text-[11px] text-foreground">
                        <span className="truncate">{p.label}</span>
                        {p.type === "MULTIMODAL" ? (
                          <Badge variant="outline" className="text-[9px] px-1 py-0 uppercase">
                            <ImageIcon className="h-2.5 w-2.5 mr-1" /> VLM
                          </Badge>
                        ) : (
                          <Badge variant="outline" className="text-[9px] px-1 py-0 uppercase">
                            <FileText className="h-2.5 w-2.5 mr-1" /> TXT
                          </Badge>
                        )}
                      </div>
                      <p className="line-clamp-2 text-[10px] text-muted-foreground font-mono">
                        {p.text}
                      </p>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Runner Logs / Aggregated Results */}
        <div className="relative flex min-h-[300px] flex-col overflow-hidden rounded-sm border-2 border-border bg-card shadow-sm lg:col-span-2">
          <div className="flex h-8 items-center justify-between border-b-2 border-border bg-muted/50 px-4">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
              {isCompleted ? "aggregated_results.out" : "runner.log"}
            </span>
            <div className={`h-1.5 w-1.5 rounded-full ${isRunning ? "animate-pulse bg-primary/80" : "bg-border"}`} />
          </div>
          <div className="flex-1 space-y-1 overflow-auto p-4 font-mono text-[11px] leading-5 text-muted-foreground">
            {logs.map((line, i) => (
              <p key={i} className="whitespace-pre-wrap">
                <span className="mr-2 text-primary/70">›</span>
                {line}
              </p>
            ))}
            {isRunning && <p className="animate-pulse text-primary">_</p>}
          </div>
        </div>
      </div>

      {ranked.length > 0 && (
        <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
          <div className="flex h-8 items-center border-b-2 border-border bg-muted/50 px-4">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">resultados por modelo</span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left font-mono text-xs">
              <thead className="text-[10px] uppercase tracking-wider text-muted-foreground">
                <tr className="border-b border-border">
                  <th className="px-4 py-3">Modelo</th>
                  <th className="px-4 py-3">Perfil</th>
                  <th className="px-4 py-3">Tok/s</th>
                  <th className="px-4 py-3">TTFT</th>
                  <th className="px-4 py-3">RAM</th>
                </tr>
              </thead>
              <tbody>
                {ranked.map((r) => (
                  <tr key={`${r.model}-${r.profile}`} className="border-b border-border/50">
                    <td className="px-4 py-3 font-semibold text-foreground">{r.model}</td>
                    <td className="px-4 py-3 text-muted-foreground">{r.profile}</td>
                    <td className="px-4 py-3 text-primary">{r.oom ? "OOM" : r.tpsAvg ? r.tpsAvg.toFixed(1) : "—"}</td>
                    <td className="px-4 py-3">{r.ttftAvg ? `${r.ttftAvg.toFixed(1)} s` : "—"}</td>
                    <td className="px-4 py-3">{r.ramAvg ? `${r.ramAvg.toFixed(1)} GB` : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {isCompleted && (
        <div className="grid grid-cols-2 gap-4">
          <div className="rounded-sm border-2 border-border bg-background/50 p-6">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">Latência média</span>
            <p className="font-mono text-3xl font-bold">
              {Number(latency).toFixed(2)}
              <span className="ml-1 text-sm text-primary">s</span>
            </p>
          </div>
          <div className="rounded-sm border-2 border-border bg-background/50 p-6">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">Throughput</span>
            <p className="font-mono text-3xl font-bold">
              {Number(throughput).toFixed(2)}
              <span className="ml-1 text-sm text-primary">t/s</span>
            </p>
          </div>
          <div className="col-span-2 rounded-sm border-2 border-border bg-background/50 p-6">
            <span className="mb-3 flex justify-between font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
              <span>Taxa de sucesso</span>
              <span className="text-primary">{Number(success).toFixed(0)}%</span>
            </span>
            <div className="h-3 overflow-hidden rounded-sm border-2 border-border bg-muted">
              <div className="h-full bg-primary/80" style={{ width: `${Number(success)}%` }} />
            </div>
          </div>
        </div>
      )}
    </motion.div>
  );
}

