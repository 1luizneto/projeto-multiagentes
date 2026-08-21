"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Play, BrainCircuit, Server, Settings2, Activity, ArrowLeft, TerminalSquare, MessageSquare, AlertCircle } from "lucide-react";
import { motion } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Tooltip, TooltipProvider } from "@/components/ui/tooltip";
import { MultiSelect } from "@/components/ui/multi-select";
import { fetchAPI } from "@/lib/api";
import { promptService } from "@/lib/services/prompt-service";
import { PromptItem } from "@/types/prompt";

export default function NewBenchmarkPage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [name, setName] = useState("");
  const [selectedModels, setSelectedModels] = useState<string[]>([]);
  const [selectedHardware, setSelectedHardware] = useState<string[]>([]);
  const [selectedPrompts, setSelectedPrompts] = useState<string[]>([]);
  // Iniciando com 5 para respeitar a regra do backend logo de cara
  const [executions, setExecutions] = useState("5");

  const [availableModels, setAvailableModels] = useState<{label: string, value: string}[]>([]);
  const [availableProfiles, setAvailableProfiles] = useState<{label: string, value: string}[]>([]);
  const [availablePrompts, setAvailablePrompts] = useState<PromptItem[]>([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [modelsData, profilesData, promptsData] = await Promise.all([
          fetchAPI("/benchmarks/modelos/"),
          fetchAPI("/hardware-profiles/"),
          promptService.getPrompts()
        ]);

        if (modelsData) {
          setAvailableModels(modelsData.map((m: any) => ({ label: m.name, value: m.id })));
        }
        if (profilesData) {
          setAvailableProfiles(profilesData.map((p: any) => ({ label: p.name, value: p.id.toString() })));
        }
        if (promptsData) {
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

    // Validações no frontend antes de bater no backend
    if (selectedModels.length < 1 || selectedModels.length > 3) return alert("Selecione de 1 a 3 modelos.");
    if (selectedHardware.length < 1 || selectedHardware.length > 5) return alert("Selecione de 1 a 5 perfis de hardware.");
    if (selectedPrompts.length === 0) return alert("Selecione pelo menos um prompt.");
    if (numExecutions < 5) return; // O aviso visual já guiará o usuário

    setIsSubmitting(true);

    try {
      const promptsPayload = selectedPrompts.map(id => {
        const p = availablePrompts.find(prompt => prompt.id === id);
        return {
          id: p?.id,
          label: p?.label,
          text: p?.text,
          type: p?.type,
          expected_response: p?.expected_response || null
        };
      });

      // 1. Cria o benchmark (precisamos aguardar para pegar o ID)
      const benchData = await fetchAPI("/benchmarks/benchmarks/", {
        method: "POST",
        body: JSON.stringify({
          name: name,
          number_of_executions: numExecutions,
          slm_models: selectedModels,
          hardware_profiles: selectedHardware.map(Number),
          generation_parameters: {
            temperature: 0.7,
            num_ctx: 2048,
            repeat_penalty: 1.1,
            top_k: 40,
            top_p: 0.9,
            fixed_for_all: true
          },
          prompts: promptsPayload
        }),
      });

      // 2. Dispara a execução SEM o 'await' para não travar a tela
      fetchAPI(`/benchmarks/benchmarks/${benchData.id}/executar/`, {
        method: "POST",
        body: JSON.stringify({ strategy: "SEQUENTIAL" })
      }).catch(err => {
        console.error("Erro ao iniciar a execução do benchmark no backend:", err);
      });

      // 3. Redireciona imediatamente
      router.push(`/benchmarks/${benchData.id}`);

    } catch (error) {
      console.error(error);
      alert("Falha ao criar o benchmark. Verifique o console.");
      setIsSubmitting(false);
    }
  };

  const isInvalidExecutions = parseInt(executions, 10) < 5;

  return (
    <TooltipProvider delayDuration={300}>
      <motion.div initial={{ opacity: 0, y: 15 }} animate={{ opacity: 1, y: 0 }} className="p-6 md:p-12 max-w-4xl mx-auto space-y-6">
        <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-6">
          <div>
            <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
              <TerminalSquare className="h-8 w-8 text-primary" />
              Novo Benchmark
            </h1>
            <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono">
              Jobs de inferência em matriz
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/benchmarks">
              <Button variant="outline" size="icon"><ArrowLeft className="h-4 w-4" /></Button>
            </Link>
          </div>
        </header>

        <motion.div className="border-2 border-border rounded-sm bg-card overflow-hidden shadow-sm relative">
          <form onSubmit={handleExecute} className="relative z-10 p-6 md:p-8 space-y-10">
            <div className="space-y-4">
              <Label className="font-bold text-xs uppercase tracking-wider text-muted-foreground">Job Name</Label>
              <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex: Avaliação Noturna LLaMA" />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              <div className="space-y-4">
                <div className="flex items-center gap-2 border-b-2 border-border/50 pb-2">
                  <BrainCircuit className="h-4 w-4 text-primary" />
                  <Label className="font-bold text-xs uppercase text-foreground">Modelos SLM (1-3)</Label>
                </div>
                <MultiSelect
                  options={availableModels}
                  value={selectedModels}
                  onValueChange={setSelectedModels}
                  placeholder="Selecione até 3 modelos..."
                  maxCount={3}
                />
              </div>

              <div className="space-y-4">
                <div className="flex items-center gap-2 border-b-2 border-border/50 pb-2">
                  <Server className="h-4 w-4 text-primary" />
                  <Label className="font-bold text-xs uppercase text-foreground">Hardware Profiles (1-5)</Label>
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

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              <div className="space-y-4">
                <div className="flex items-center gap-2 border-b-2 border-border/50 pb-2">
                  <MessageSquare className="h-4 w-4 text-primary" />
                  <Label className="font-bold text-xs uppercase text-foreground">Prompts</Label>
                </div>
                <MultiSelect
                  options={availablePrompts.map(p => ({ label: p.label, value: p.id as string }))}
                  value={selectedPrompts}
                  onValueChange={setSelectedPrompts}
                  placeholder="Selecione os prompts..."
                />
              </div>

              <div className="space-y-4">
                <div className="flex items-center gap-2 border-b-2 border-border/50 pb-2">
                  <Settings2 className="h-4 w-4 text-muted-foreground" />
                  <Label className="font-bold text-xs uppercase text-muted-foreground">Nº Execuções por combinação</Label>
                </div>
                <Input
                  required
                  type="number"
                  min="5"
                  value={executions}
                  onChange={(e) => setExecutions(e.target.value)}
                  className={isInvalidExecutions ? "border-destructive focus-visible:ring-destructive" : ""}
                />
                {isInvalidExecutions && (
                  <p className="text-[11px] text-destructive font-semibold flex items-center gap-1 mt-1">
                    <AlertCircle className="h-3 w-3" />
                    O mínimo necessário para o benchmark são 5 execuções.
                  </p>
                )}
              </div>
            </div>

            <div className="flex justify-end pt-4">
              <Button type="submit" disabled={isSubmitting || isInvalidExecutions} className="w-full md:w-auto px-12 h-14">
                {isSubmitting ? <Activity className="h-5 w-5 animate-pulse" /> : <Play className="h-5 w-5 fill-current" />}
                {isSubmitting ? "Criando & Lançando..." : "Criar & Executar"}
              </Button>
            </div>
          </form>
        </motion.div>
      </motion.div>
    </TooltipProvider>
  );
}
