"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Play, BrainCircuit, Server, Settings2, Activity, ArrowLeft, TerminalSquare } from "lucide-react";
import { motion } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { fetchAPI } from "@/lib/api"; // <-- Ajuste o caminho

export default function NewBenchmarkPage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [name, setName] = useState("");
  const [model, setModel] = useState("");
  const [hardware, setHardware] = useState("");
  const [executions, setExecutions] = useState("1");

  const [availableModels, setAvailableModels] = useState<any[]>([]);
  const [availableProfiles, setAvailableProfiles] = useState<any[]>([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [modelsData, profilesData] = await Promise.all([
          fetchAPI("/benchmarks/modelos/"),
          fetchAPI("/hardware-profiles/")
        ]);
        if (modelsData) setAvailableModels(modelsData);
        if (profilesData) setAvailableProfiles(profilesData);
      } catch (error) {
        console.error("Erro ao carregar selects:", error);
      }
    };
    fetchData();
  }, []);

  const handleExecute = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      // 1. Criar Configuração de Benchmark
      const benchData = await fetchAPI("/benchmarks/benchmarks/", {
        method: "POST",
        body: JSON.stringify({
          name: name,
          number_of_executions: parseInt(executions, 10),
          slm_models: [model],
          hardware_profiles: [parseInt(hardware, 10)],
          generation_parameters: {
            temperature: 0.7,
            num_ctx: 2048,
            repeat_penalty: 1.1,
            top_k: 40,
            top_p: 0.9,
            fixed_for_all: true
          },
          prompts: [{ label: "Default", text: "Escreva um resumo.", type: "TEXT" }]
        }),
      });

      // 2. Disparar Execução
      await fetchAPI(`/benchmarks/benchmarks/${benchData.id}/executar/`, {
        method: "POST",
        body: JSON.stringify({ strategy: "SEQUENTIAL" })
      });

      router.push("/benchmarks");
    } catch (error) {
      console.error(error);
      alert("Falha ao lançar o benchmark. Verifique o console.");
      setIsSubmitting(false);
    }
  };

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
              Jobs de inferência em perfis edge
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link href="/benchmarks">
              <Tooltip>
                <TooltipTrigger asChild>
                  <Button variant="outline" size="icon" className="rounded-sm border-2 border-border shadow-sm hover:bg-secondary">
                    <ArrowLeft className="h-4 w-4" />
                  </Button>
                </TooltipTrigger>
                <TooltipContent side="bottom" className="font-mono text-xs uppercase">Cancelar</TooltipContent>
              </Tooltip>
            </Link>
          </div>
        </header>

        <motion.div initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ delay: 0.1 }} className="border-2 border-border rounded-sm bg-card overflow-hidden shadow-sm relative">
          <div className="h-8 border-b-2 border-border bg-muted/50 flex items-center justify-between px-4">
            <span className="text-[10px] font-mono font-bold uppercase tracking-widest text-muted-foreground">launch_sequence.cfg</span>
            <div className="flex gap-1.5">
              <div className="w-1.5 h-1.5 rounded-full bg-border" />
              <div className="w-1.5 h-1.5 rounded-full bg-border" />
              <div className="w-1.5 h-1.5 rounded-full bg-primary/80 animate-pulse" />
            </div>
          </div>
          <div className="absolute inset-0 opacity-[0.02] pointer-events-none mt-8" style={{ backgroundImage: "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)", backgroundSize: "16px 16px" }} />

          <form onSubmit={handleExecute} className="relative z-10 p-6 md:p-8 space-y-10">
            <div className="space-y-4">
              <Label className="font-bold text-xs uppercase tracking-wider text-muted-foreground">Job Name</Label>
              <Input
                required value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex: Avaliação Noturna LLaMA"
                className="rounded-sm border-2 border-border bg-background/50 font-mono focus-visible:ring-primary/50 focus-visible:border-primary h-11"
              />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              <div className="space-y-4">
                <div className="flex items-center gap-2 border-b-2 border-border/50 pb-2">
                  <BrainCircuit className="h-4 w-4 text-primary" />
                  <Label className="font-bold text-xs uppercase tracking-wider text-foreground">Target Model</Label>
                </div>
                <Select value={model} onValueChange={setModel} required>
                  <SelectTrigger className="w-full rounded-sm border-2 border-border bg-background/50 font-mono focus:ring-primary/50 focus:border-primary h-11">
                    <SelectValue placeholder="Selecione o SLM..." />
                  </SelectTrigger>
                  <SelectContent className="rounded-sm border-2 border-border font-mono">
                    {availableModels.map(m => (
                      <SelectItem key={m.id} value={m.id}>{m.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>

              <div className="space-y-4">
                <div className="flex items-center gap-2 border-b-2 border-border/50 pb-2">
                  <Server className="h-4 w-4 text-primary" />
                  <Label className="font-bold text-xs uppercase tracking-wider text-foreground">Hardware Profile</Label>
                </div>
                <Select value={hardware} onValueChange={setHardware} required>
                  <SelectTrigger className="w-full rounded-sm border-2 border-border bg-background/50 font-mono focus:ring-primary/50 focus:border-primary h-11">
                    <SelectValue placeholder="Selecione o Profile..." />
                  </SelectTrigger>
                  <SelectContent className="rounded-sm border-2 border-border font-mono">
                    {availableProfiles.map(p => (
                      <SelectItem key={p.id} value={p.id.toString()}>{p.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              </div>
            </div>

            <div className="space-y-4">
               <div className="flex items-center gap-2 border-b-2 border-border/50 pb-2">
                  <Settings2 className="h-4 w-4 text-muted-foreground" />
                  <Label className="font-bold text-xs uppercase tracking-wider text-muted-foreground">Executions & Params</Label>
                </div>
                <div className="flex gap-4 items-center">
                  <div className="w-32 space-y-2">
                     <Label className="text-[10px] uppercase font-mono text-muted-foreground">Nº Execuções</Label>
                     <Input required type="number" min="1" value={executions} onChange={(e) => setExecutions(e.target.value)} className="rounded-sm border-2 border-border bg-background/50 font-mono h-11" />
                  </div>
                  <div className="flex-1 p-3 border-2 border-border border-dashed rounded-sm bg-muted/20 flex items-center justify-center h-[76px] mt-6">
                    <p className="text-[10px] font-mono text-muted-foreground uppercase tracking-widest text-center">
                      Usando Prompts Globais e Parâmetros de Geração (Default)
                    </p>
                  </div>
                </div>
            </div>

            <div className="flex justify-end pt-4">
              <motion.div whileHover={!isSubmitting ? { scale: 1.02 } : {}} whileTap={!isSubmitting ? { scale: 0.98 } : {}} className="w-full md:w-auto">
                <Button type="submit" disabled={isSubmitting} className="w-full md:w-auto gap-3 rounded-sm border-2 border-primary bg-primary/10 text-primary hover:bg-primary hover:text-primary-foreground shadow-sm font-bold uppercase tracking-widest text-sm h-14 px-12 transition-all">
                  {isSubmitting ? <Activity className="h-5 w-5 animate-pulse" /> : <Play className="h-5 w-5 fill-current" />}
                  {isSubmitting ? "Criando & Lançando..." : "Criar & Executar"}
                </Button>
              </motion.div>
            </div>
          </form>
        </motion.div>
      </motion.div>
    </TooltipProvider>
  );
}
