"use client";

import React, { useState, useEffect, useCallback } from "react";
import { toast } from "sonner";
import { Boxes, Search, Download, Trash2, Loader2, CheckCircle2 } from "lucide-react";
import { motion } from "framer-motion";

import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Skeleton } from "@/components/ui/skeleton";
import {
  modelService,
  type CatalogModel,
  type InstalledModel,
} from "@/lib/services/model-service";

// Linha unificada exibida na tela (catálogo ou instalados locais).
interface Row {
  key: string;
  name: string;
  description: string;
  typeLabel: string;
  sizes: string[];
  capabilities: string[];
  installRef: string;
  isInstalled: boolean;
  installedId: string | null;
}

// Rótulo de tipo exibido: TEXT | IMAGE | IMAGE/VIDEO (derivado das capabilities
// e do model_type do backend).
function typeLabel(modelType: string, capabilities: string[]): string {
  const caps = capabilities.map((c) => c.toLowerCase());
  if (caps.some((c) => c.includes("video") || c.includes("audio"))) return "IMAGE/VIDEO";
  if (
    caps.some((c) => ["vision", "image", "clip", "mllama", "llava"].some((k) => c.includes(k))) ||
    modelType === "MULTIMODAL" ||
    modelType === "VISION_LANGUAGE"
  )
    return "IMAGE";
  return "TEXT";
}

const catalogToRow = (m: CatalogModel): Row => ({
  key: m.name,
  name: m.name,
  description: m.description,
  typeLabel: typeLabel("", m.capabilities),
  sizes: m.sizes,
  capabilities: m.capabilities,
  installRef: m.install_ref,
  isInstalled: m.is_installed,
  installedId: m.installed_id,
});

const installedToRow = (m: InstalledModel): Row => ({
  key: m.id,
  name: m.name,
  description: m.description,
  typeLabel: typeLabel(m.model_type, m.capabilities),
  sizes: m.catalog_sizes.length ? m.catalog_sizes : [m.tag],
  capabilities: m.capabilities,
  installRef: `${m.name}:${m.tag}`,
  isInstalled: true,
  installedId: m.id,
});

export default function ModelsManagementPage() {
  const [query, setQuery] = useState("");
  const [installedOnly, setInstalledOnly] = useState(false);
  const [rows, setRows] = useState<Row[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  // Estado de operação por linha (instalar/remover em andamento).
  const [busy, setBusy] = useState<Record<string, string>>({});

  const loadInstalled = useCallback(async () => {
    setIsLoading(true);
    try {
      const data = await modelService.getInstalled();
      setRows(data.map(installedToRow));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Erro ao carregar modelos instalados.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  const runSearch = useCallback(async (q: string) => {
    if (!q.trim()) {
      setRows([]);
      return;
    }
    setIsLoading(true);
    try {
      const data = await modelService.search(q);
      setRows(data.map(catalogToRow));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Erro ao buscar no catálogo do Ollama.");
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Sem busca (ou filtro ligado) → lista os instalados, para a tela não abrir
  // vazia. Com termo de busca → catálogo público (com debounce).
  useEffect(() => {
    if (installedOnly || !query.trim()) {
      loadInstalled();
      return;
    }
    const t = setTimeout(() => runSearch(query), 400);
    return () => clearTimeout(t);
  }, [query, installedOnly, loadInstalled, runSearch]);

  const refresh = () =>
    installedOnly || !query.trim() ? loadInstalled() : runSearch(query);

  const handleInstall = async (row: Row) => {
    setBusy((b) => ({ ...b, [row.key]: "Instalando..." }));
    try {
      await modelService.install(
        row.installRef,
        { description: row.description, capabilities: row.capabilities, sizes: row.sizes },
        (chunk) => {
          const total = Number(chunk.total) || 0;
          const completed = Number(chunk.completed) || 0;
          const pct = total > 0 ? Math.round((completed / total) * 100) : null;
          const status = typeof chunk.status === "string" ? chunk.status : "baixando";
          setBusy((b) => ({
            ...b,
            [row.key]: pct !== null ? `${status} ${pct}%` : status,
          }));
        }
      );
      toast.success(`Modelo ${row.installRef} instalado.`);
      await refresh();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Falha ao instalar o modelo.");
    } finally {
      setBusy((b) => {
        const rest = { ...b };
        delete rest[row.key];
        return rest;
      });
    }
  };

  const handleRemove = async (row: Row) => {
    if (!row.installedId) return;
    setBusy((b) => ({ ...b, [row.key]: "Removendo..." }));
    try {
      await modelService.remove(row.installedId);
      toast.success(`Modelo ${row.name} removido.`);
      await refresh();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Falha ao remover o modelo.");
    } finally {
      setBusy((b) => {
        const rest = { ...b };
        delete rest[row.key];
        return rest;
      });
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-7xl space-y-8 p-6 md:p-12"
    >
      <header className="flex flex-col gap-4 border-b-2 border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
            <Boxes className="h-8 w-8 text-primary" />
            MODELOS
          </h1>
          <p className="mt-1 font-mono text-sm font-medium uppercase tracking-wider text-muted-foreground">
            Catálogo Ollama · instalar e remover modelos locais
          </p>
        </div>
      </header>

      <div className="flex flex-col items-center justify-between gap-3 rounded-sm border border-border bg-card p-3 sm:flex-row">
        <div className="relative w-full sm:w-96">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Buscar no catálogo (ex.: gemma, llama, qwen)..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            disabled={installedOnly}
            className="rounded-sm pl-9 font-mono text-xs"
          />
        </div>
        <label className="flex items-center gap-2 font-mono text-[11px] uppercase tracking-widest text-muted-foreground">
          <Switch checked={installedOnly} onCheckedChange={setInstalledOnly} />
          Somente instalados
        </label>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-20 w-full rounded-sm bg-muted/60" />
          ))}
        </div>
      ) : rows.length === 0 ? (
        <div className="rounded-sm border-2 border-dashed border-border bg-secondary/10 py-20 text-center">
          <p className="font-mono text-muted-foreground">
            {query.trim()
              ? "> 0 resultados.log"
              : "> 0 modelos_instalados.log · busque acima para instalar"}
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {rows.map((row) => {
            const busyLabel = busy[row.key];
            const isBusy = Boolean(busyLabel);
            return (
              <div
                key={row.key}
                className="flex flex-col gap-3 rounded-sm border border-border bg-card p-4 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-sm font-bold">{row.name}</span>
                    {row.isInstalled && (
                      <Badge variant="secondary" className="gap-1 rounded-sm font-mono text-[10px]">
                        <CheckCircle2 className="h-3 w-3 text-primary" /> instalado
                      </Badge>
                    )}
                  </div>
                  {row.description && (
                    <p className="mt-1 line-clamp-2 text-sm text-muted-foreground">{row.description}</p>
                  )}
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    <Badge variant="outline" className="rounded-sm font-mono text-[10px] font-bold">
                      {row.typeLabel}
                    </Badge>
                    {row.capabilities.map((c) => (
                      <Badge key={c} variant="outline" className="rounded-sm font-mono text-[10px] text-indigo-500">
                        {c}
                      </Badge>
                    ))}
                    {row.sizes.map((s) => (
                      <Badge key={s} variant="outline" className="rounded-sm font-mono text-[10px]">
                        {s}
                      </Badge>
                    ))}
                  </div>
                </div>

                <div className="shrink-0">
                  {row.isInstalled ? (
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={isBusy}
                      onClick={() => handleRemove(row)}
                      className="gap-2 rounded-sm border-destructive/50 font-mono text-xs uppercase tracking-wider text-destructive hover:bg-destructive/10"
                    >
                      {isBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Trash2 className="h-4 w-4" />}
                      {busyLabel ?? "Remover"}
                    </Button>
                  ) : (
                    <Button
                      size="sm"
                      disabled={isBusy}
                      onClick={() => handleInstall(row)}
                      title={`Instala ${row.installRef}`}
                      className="gap-2 rounded-sm border-2 border-primary font-mono text-xs font-bold uppercase tracking-wider"
                    >
                      {isBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Download className="h-4 w-4" />}
                      {busyLabel ?? "Instalar"}
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </motion.div>
  );
}
