"use client";

import { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import { BarChart3, Download, Eye, Filter } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { fetchAPI } from "@/lib/api";
import { Dialog, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";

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
  generated_response?: string | null;
  response_time?: number | null;
  generated_tokens?: number | null;
  metrics?: Record<string, unknown>;
};

type Agg = {
  model: string;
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
          <div className="w-full rounded-sm bg-primary/80" style={{ height: `${Math.max(8, (d.value / max) * 160)}px` }} />
          <span className="font-mono text-[9px] uppercase tracking-wider text-muted-foreground">{d.label}</span>
        </div>
      ))}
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
  const [executions, setExecutions] = useState<ExecutionRow[]>([]);
  const [modelFilter, setModelFilter] = useState("ALL");
  const [profileFilter, setProfileFilter] = useState("ALL");
  const [promptFilter, setPromptFilter] = useState("ALL");
  const [metric, setMetric] = useState<"tps" | "ttft" | "ram">("tps");
  const [inspect, setInspect] = useState<Agg | null>(null);

  useEffect(() => {
    fetchAPI("/benchmarks/execucoes/")
      .then((data) => setExecutions(Array.isArray(data) ? data : []))
      .catch(() => setExecutions([]));
  }, []);

  const models = [...new Set(executions.map((e) => e.model_name).filter(Boolean))] as string[];
  const profiles = [...new Set(executions.map((e) => e.hardware_profile_name).filter(Boolean))] as string[];
  const prompts = [...new Set(executions.map((e) => e.prompt_label).filter(Boolean))] as string[];

  const filtered = executions.filter((e) => {
    if (modelFilter !== "ALL" && e.model_name !== modelFilter) return false;
    if (profileFilter !== "ALL" && e.hardware_profile_name !== profileFilter) return false;
    if (promptFilter !== "ALL" && e.prompt_label !== promptFilter) return false;
    return true;
  });

  const aggregates: Agg[] = useMemo(() => {
    const map = new Map<string, ExecutionRow[]>();
    for (const e of filtered) {
      const key = `${e.model_name}|${e.hardware_profile_name}|${e.prompt_label}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(e);
    }
    return [...map.entries()].map(([key, rows]) => {
      const [model, profile, prompt] = key.split("|");
      const tps = rows
        .filter((r) => r.generated_tokens && r.response_time)
        .map((r) => (r.generated_tokens as number) / (r.response_time as number));
      const ttft = rows.filter((r) => r.response_time).map((r) => r.response_time as number);
      const ram = rows
        .map((r) => Number(r.metrics?.ram_peak_gb ?? r.metrics?.ram_gb ?? NaN))
        .filter((n) => !Number.isNaN(n));
      const response = rows.find((r) => r.generated_response)?.generated_response || "";
      return {
        model: model === "undefined" ? "—" : model,
        profile: profile === "undefined" || profile === "null" ? "—" : profile,
        prompt: prompt === "undefined" ? "—" : prompt,
        tps: mean(tps),
        ttft: mean(ttft),
        ram: mean(ram),
        n: rows.length,
        response,
      };
    });
  }, [filtered]);

  const matrixModels = [...new Set(aggregates.map((a) => a.model))];
  const matrixProfiles = [...new Set(aggregates.map((a) => a.profile))];

  const byProfile = matrixProfiles.map((profile) => {
    const rows = aggregates.filter((a) => a.profile === profile && a.tps != null);
    return { label: profile, value: mean(rows.map((r) => r.tps as number)) ?? 0 };
  });

  const ttftSeries = matrixProfiles.map((profile) => {
    const rows = aggregates.filter((a) => a.profile === profile && a.ttft != null);
    return { label: profile, value: mean(rows.map((r) => r.ttft as number)) ?? 0 };
  });

  const pareto = useMemo(() => {
    const pts = aggregates.filter((a) => a.tps != null && a.ttft != null);
    return new Set(
      pts
        .filter((p) => !pts.some((o) => o !== p && (o.tps as number) >= (p.tps as number) && (o.ttft as number) <= (p.ttft as number) && ((o.tps as number) > (p.tps as number) || (o.ttft as number) < (p.ttft as number))))
        .map((p) => `${p.model}|${p.profile}`)
    );
  }, [aggregates]);

  const kpis = {
    runs: filtered.length,
    tps: mean(aggregates.map((a) => a.tps).filter((n): n is number => n != null)),
    ttft: mean(aggregates.map((a) => a.ttft).filter((n): n is number => n != null)),
    oom: filtered.filter((e) => e.status === "FAILED" && /oom/i.test(String(e.generated_response || ""))).length,
  };

  const exportJson = () => downloadBlob("resultados.json", JSON.stringify(aggregates, null, 2), "application/json");
  const exportCsv = () => {
    const header = "model,profile,prompt,tok_s,ttft_s,ram_gb,n\n";
    const body = aggregates
      .map((a) => [a.model, a.profile, a.prompt, a.tps ?? "", a.ttft ?? "", a.ram ?? "", a.n].join(","))
      .join("\n");
    downloadBlob("resultados.csv", header + body, "text/csv");
  };

  const cellValue = (model: string, profile: string) => {
    const rows = aggregates.filter((a) => a.model === model && a.profile === profile);
    const v =
      metric === "tps"
        ? mean(rows.map((r) => r.tps).filter((n): n is number => n != null))
        : metric === "ttft"
          ? mean(rows.map((r) => r.ttft).filter((n): n is number => n != null))
          : mean(rows.map((r) => r.ram).filter((n): n is number => n != null));
    return v;
  };

  return (
    <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="mx-auto max-w-7xl space-y-8 p-6 md:p-12">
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
          <Button variant="outline" onClick={exportCsv} className="rounded-sm font-mono text-xs uppercase tracking-wider">
            <Download className="mr-2 h-3.5 w-3.5" /> CSV
          </Button>
          <Button variant="outline" onClick={exportJson} className="rounded-sm font-mono text-xs uppercase tracking-wider">
            <Download className="mr-2 h-3.5 w-3.5" /> JSON
          </Button>
        </div>
      </header>

      <div className="flex flex-wrap items-center gap-3 rounded-sm border border-border bg-card p-3">
        <Filter className="h-3.5 w-3.5 text-muted-foreground" />
        <Select value={modelFilter} onValueChange={setModelFilter}>
          <SelectTrigger className="h-9 w-40 rounded-sm font-mono text-xs">
            <SelectValue placeholder="Modelo" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">Todos modelos</SelectItem>
            {models.map((m) => (
              <SelectItem key={m} value={m}>{m}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={profileFilter} onValueChange={setProfileFilter}>
          <SelectTrigger className="h-9 w-40 rounded-sm font-mono text-xs">
            <SelectValue placeholder="Perfil" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">Todos perfis</SelectItem>
            {profiles.map((m) => (
              <SelectItem key={m} value={m}>{m}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <Select value={promptFilter} onValueChange={setPromptFilter}>
          <SelectTrigger className="h-9 w-40 rounded-sm font-mono text-xs">
            <SelectValue placeholder="Prompt" />
          </SelectTrigger>
          <SelectContent>
            <SelectItem value="ALL">Todos prompts</SelectItem>
            {prompts.map((m) => (
              <SelectItem key={m} value={m}>{m}</SelectItem>
            ))}
          </SelectContent>
        </Select>
        <div className="ml-auto flex rounded-sm border border-border p-1">
          {(["tps", "ttft", "ram"] as const).map((m) => (
            <Button key={m} size="sm" variant={metric === m ? "default" : "ghost"} className="h-7 rounded-sm font-mono text-[10px] uppercase" onClick={() => setMetric(m)}>
              {m === "tps" ? "Tokens/s" : m === "ttft" ? "TTFT" : "RAM pico"}
            </Button>
          ))}
        </div>
      </div>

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

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
          <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">Throughput por perfil</span>
            <span className="font-mono text-[10px] uppercase text-muted-foreground">tok/s</span>
          </div>
          <BarChart data={byProfile} />
        </div>
        <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
          <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
            <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">TTFT por perfil</span>
            <span className="font-mono text-[10px] uppercase text-muted-foreground">menor é melhor</span>
          </div>
          <LineChart data={ttftSeries} />
        </div>
      </div>

      <div className="overflow-hidden rounded-sm border-2 border-border bg-card">
        <div className="flex h-8 items-center justify-between border-b border-border bg-muted/50 px-4">
          <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">Matriz modelo × perfil</span>
          <span className="font-mono text-[10px] uppercase text-muted-foreground">fronteira de pareto marcada</span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left font-mono text-xs">
            <thead>
              <tr className="border-b border-border text-[10px] uppercase tracking-wider text-muted-foreground">
                <th className="px-4 py-3">Modelo</th>
                {matrixProfiles.map((p) => (
                  <th key={p} className="px-4 py-3">{p}</th>
                ))}
                <th className="px-4 py-3 text-right">Resposta</th>
              </tr>
            </thead>
            <tbody>
              {matrixModels.map((model) => (
                <tr key={model} className="border-b border-border/50">
                  <td className="px-4 py-3 font-semibold">{model}</td>
                  {matrixProfiles.map((profile) => {
                    const v = cellValue(model, profile);
                    const onFront = pareto.has(`${model}|${profile}`);
                    return (
                      <td key={profile} className="px-4 py-3">
                        <span className={`inline-block min-w-12 rounded-sm border px-2 py-1 text-center ${onFront ? "border-primary bg-primary/15 text-primary" : "border-border bg-secondary/40"}`}>
                          {v == null ? "—" : metric === "ttft" ? v.toFixed(2) : v.toFixed(1)}
                        </span>
                      </td>
                    );
                  })}
                  <td className="px-4 py-3 text-right">
                    <Button
                      size="icon"
                      variant="ghost"
                      className="h-8 w-8"
                      onClick={() => setInspect(aggregates.find((a) => a.model === model) || null)}
                    >
                      <Eye className="h-4 w-4" />
                    </Button>
                  </td>
                </tr>
              ))}
              {matrixModels.length === 0 && (
                <tr>
                  <td colSpan={99} className="px-4 py-10 text-center text-muted-foreground">
                    Sem execuções para montar a matriz.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      <Dialog open={!!inspect} onOpenChange={(o) => !o && setInspect(null)}>
        <DialogHeader>
          <DialogTitle className="font-mono text-sm uppercase tracking-wider">{inspect?.model}</DialogTitle>
          <DialogDescription className="font-mono text-xs">
            {inspect?.profile} · {inspect?.prompt}
          </DialogDescription>
        </DialogHeader>
        <pre className="max-h-80 overflow-auto rounded-sm border border-border bg-muted/30 p-4 font-mono text-xs whitespace-pre-wrap">
          {inspect?.response || "Sem texto gerado para esta combinação."}
        </pre>
      </Dialog>
    </motion.div>
  );
}
