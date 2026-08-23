"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import {
  Play,
  BrainCircuit,
  Server,
  Settings2,
  Activity,
  ArrowLeft,
  TerminalSquare,
  MessageSquare,
  AlertCircle,
  FileText,
  ImageIcon,
} from "lucide-react";
import { motion } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { MultiSelect } from "@/components/ui/multi-select";
import { fetchAPI } from "@/lib/api";
import { promptService } from "@/lib/services/prompt-service";
import { PromptItem } from "@/types/prompt";
import { formatModelDisplayName } from "@/lib/utils";
import { modelKind } from "@/lib/model-utils";
import { TypeBadge } from "@/components/type-badge";

export default function NewBenchmarkPage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [name, setName] = useState("");
  const [selectedModels, setSelectedModels] = useState<string[]>([]);
  const [selectedHardware, setSelectedHardware] = useState<string[]>([]);
  const [selectedPrompts, setSelectedPrompts] = useState<string[]>([]);
  const [executions, setExecutions] = useState("5");

  const [availableModels, setAvailableModels] = useState<{ label: React.ReactNode; value: string }[]>([]);
  const [availableProfiles, setAvailableProfiles] = useState<{ label: string; value: string }[]>([]);
  const [availablePrompts, setAvailablePrompts] = useState<PromptItem[]>([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [modelsData, profilesData, promptsData] = await Promise.all([
          fetchAPI("/benchmarks/modelos/").catch(() => []),
          fetchAPI("/hardware-profiles/").catch(() => []),
          promptService.getPrompts().catch(() => []),
        ]);

        if (Array.isArray(modelsData)) {
          setAvailableModels(
            modelsData.map(
              (m: {
                id: string;
                name: string;
                tag?: string;
                model_type?: string;
                capabilities?: string[];
              }) => {
                const caps = Array.isArray(m.capabilities) ? m.capabilities : [];
                return {
                  label: (
                    <span className="flex w-full items-center gap-2">
                      <span className="truncate">
                        {formatModelDisplayName(m.name, m.tag)}
                        {caps.length > 0 && (
                          <span className="text-muted-foreground"> · {caps.join(", ")}</span>
                        )}
                      </span>
                      <TypeBadge kind={modelKind(m.model_type ?? "", caps)} className="ml-auto shrink-0" />
                    </span>
                  ),
                  value: m.id,
                };
              }
            )
          );
        }
        if (Array.isArray(profilesData)) {
          setAvailableProfiles(
            profilesData.map((p: { id: number; name: string }) => ({
              label: p.name,
              value: p.id.toString(),
            }))
          );
        }
        if (Array.isArray(promptsData)) {
          setAvailablePrompts(promptsData);
        }
      } catch (error) {
        console.error("Erro ao carregar dependências:", error);
      }
    };
    fetchData();
  }, []);

  const handleExecute = async (e: React.FormEvent) => {
    e.preventDefault();

    const numExecutions = parseInt(executions, 10);

    if (!name.trim()) {
      toast.error("Informe um nome para o benchmark.");
      return;
    }
    if (selectedModels.length < 1 || selectedModels.length > 3) {
      toast.error("Selecione de 1 a 3 modelos SLM.");
      return;
    }
    if (selectedHardware.length < 1 || selectedHardware.length > 5) {
      toast.error("Selecione de 1 a 5 perfis de hardware.");
      return;
    }
    if (selectedPrompts.length === 0) {
      toast.error("Selecione pelo menos 1 prompt para o teste.");
      return;
    }
    if (isNaN(numExecutions) || numExecutions < 5 || numExecutions > 21 || numExecutions % 2 === 0) {
      toast.error("Repetições por célula deve ser um número ímpar entre 5 e 21.");
      return;
    }

    setIsSubmitting(true);

    try {
      const promptsPayload = selectedPrompts.map((id) => {
        const p = availablePrompts.find((prompt) => prompt.id === id);
        return {
          id: p?.id,
          label: p?.label,
          text: p?.text,
          type: p?.type,
          expected_response: p?.expected_response || null,
        };
      });

      // 1. Cria o benchmark
      const benchData = await fetchAPI("/benchmarks/benchmarks/", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          number_of_executions: numExecutions,
          slm_models: selectedModels,
          hardware_profiles: selectedHardware.map(Number),
          generation_parameters: {
            temperature: 0.7,
            num_ctx: 2048,
            repeat_penalty: 1.1,
            top_k: 40,
            top_p: 0.9,
            fixed_for_all: true,
          },
          prompts: promptsPayload,
        }),
      });

      // 2. Dispara a execução em segundo plano
      fetchAPI(`/benchmarks/benchmarks/${benchData.id}/executar/`, {
        method: "POST",
        body: JSON.stringify({ strategy: "SEQUENTIAL" }),
      }).catch((err) => {
        console.error("Erro ao iniciar a execução do benchmark no backend:", err);
      });

      toast.success("Benchmark criado e execução iniciada!");
      // 3. Redireciona imediatamente
      router.push(`/benchmarks/${benchData.id}`);
    } catch (error: unknown) {
      console.error(error);
      toast.error(error instanceof Error ? error.message : "Falha ao criar o benchmark.");
      setIsSubmitting(false);
    }
  };

  // Repetições por célula: 5 a 21, apenas ímpares.
  const numExec = parseInt(executions, 10);
  const executionsError = isNaN(numExec)
    ? "Informe um número."
    : numExec < 5
    ? "O mínimo é 5."
    : numExec > 21
    ? "O máximo é 21."
    : numExec % 2 === 0
    ? "Deve ser um valor ímpar."
    : null;
  const isInvalidExecutions = executionsError !== null;

  return (
    <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} className="p-6 md:p-12 max-w-4xl mx-auto space-y-6">
      <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-6 border-b-2 border-border pb-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
            <TerminalSquare className="h-8 w-8 text-primary" />
            NEW BENCHMARK
          </h1>
          <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono">
            Configurar matriz de inferência edge
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Link href="/benchmarks">
            <Button variant="outline" size="icon" className="rounded-sm border-2 border-border shadow-sm hover:bg-secondary">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </header>

      <motion.div className="border border-border rounded-sm bg-card overflow-visible shadow-sm font-mono">
        <form onSubmit={handleExecute} className="p-6 md:p-8 space-y-8">
          <div className="space-y-2">
            <Label className="font-bold text-xs uppercase tracking-wider text-muted-foreground">
              Nome do Job / Benchmark <span className="text-primary">*</span>
            </Label>
            <Input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="ex: Avaliação de Resumo Noturno Llama"
              className="rounded-sm font-mono text-sm"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-3">
              <div className="flex items-center gap-2 border-b border-border/50 pb-2">
                <BrainCircuit className="h-4 w-4 text-primary" />
                <Label className="font-bold text-xs uppercase text-foreground">Modelos SLM (1 a 3)</Label>
              </div>
              <MultiSelect
                options={availableModels}
                value={selectedModels}
                onValueChange={setSelectedModels}
                placeholder="Selecione até 3 modelos..."
                maxCount={3}
              />
            </div>

            <div className="space-y-3">
              <div className="flex items-center gap-2 border-b border-border/50 pb-2">
                <Server className="h-4 w-4 text-primary" />
                <Label className="font-bold text-xs uppercase text-foreground">Hardware Profiles (1 a 5)</Label>
              </div>
              <MultiSelect
                options={availableProfiles}
                value={selectedHardware}
                onValueChange={setSelectedHardware}
                placeholder="Selecione até 5 perfis..."
                maxCount={5}
              />
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="space-y-3">
              <div className="flex items-center gap-2 border-b border-border/50 pb-2">
                <MessageSquare className="h-4 w-4 text-primary" />
                <Label className="font-bold text-xs uppercase text-foreground">Prompts de Avaliação</Label>
              </div>
              <MultiSelect
                options={availablePrompts.map((p) => ({
                  label: (
                    <span className="flex w-full items-center gap-2">
                      <span className="truncate">{p.label}</span>
                      <TypeBadge kind={p.type} className="ml-auto shrink-0" />
                    </span>
                  ),
                  value: p.id as string,
                }))}
                value={selectedPrompts}
                onValueChange={setSelectedPrompts}
                placeholder="Selecione os prompts..."
              />
            </div>

            <div className="space-y-3">
              <div className="flex items-center gap-2 border-b border-border/50 pb-2">
                <Settings2 className="h-4 w-4 text-muted-foreground" />
                <Label className="font-bold text-xs uppercase text-muted-foreground">Repetições por Célula (5 a 21, ímpar)</Label>
              </div>
              <Input
                required
                type="number"
                min="5"
                max="21"
                step="2"
                value={executions}
                onChange={(e) => setExecutions(e.target.value)}
                className={`min-h-[44px] w-full rounded-sm border-2 bg-background/50 px-3 font-mono text-sm ${
                  isInvalidExecutions
                    ? "border-destructive focus-visible:ring-destructive"
                    : "border-border"
                }`}
              />
              {isInvalidExecutions && (
                <p className="text-[11px] text-destructive font-semibold flex items-center gap-1 mt-1 font-mono">
                  <AlertCircle className="h-3 w-3" />
                  {executionsError}
                </p>
              )}
            </div>
          </div>

          <div className="flex justify-end pt-4 border-t border-border">
            <Button
              type="submit"
              disabled={isSubmitting || isInvalidExecutions}
              className="w-full md:w-auto px-8 h-12 gap-2 rounded-sm border-2 border-primary font-mono text-xs font-bold uppercase tracking-wider shadow-sm"
            >
              {isSubmitting ? <Activity className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4 fill-current" />}
              {isSubmitting ? "Criando & Lançando..." : "Criar & Executar Benchmark"}
            </Button>
          </div>
        </form>
      </motion.div>
    </motion.div>
  );
}

