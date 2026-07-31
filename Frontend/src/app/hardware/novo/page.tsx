"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import { ArrowLeft, Server, Cpu, MemoryStick, TerminalSquare, Save, Loader2 } from "lucide-react";
import { motion } from "framer-motion";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { fetchAPI } from "@/lib/api";

export default function CreateHardwarePage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [name, setName] = useState("");
  const [vcpus, setVcpus] = useState("");
  const [ram, setRam] = useState("");
  const [ramUnit, setRamUnit] = useState<"GB" | "MB">("GB");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      await fetchAPI("/hardware-profiles/", {
        method: "POST",
        body: JSON.stringify({
          name,
          vcpus: parseInt(vcpus),
          ram_value: parseFloat(ram),
          ram_unit: ramUnit,
        }),
      });
      toast.success("Profile criado com sucesso!");
      router.push("/hardware");
    } catch (error: any) {
      toast.error("Erro ao criar perfil", { description: error.message });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      className="p-6 md:p-12 max-w-3xl mx-auto space-y-6"
    >
      {/* Cabeçalho */}
      <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
            <TerminalSquare className="h-8 w-8 text-primary" />
            NEW PROFILE
          </h1>
          <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono">
            /sys/env/edge_devices/new
          </p>
        </div>

        {/* Ações (Ícones) + Botão Cancelar */}
        <div className="flex items-center gap-2">
          
          {/* Botão Salvar (Apenas Ícone) */}
          <motion.div whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}>
            <Button
              form="perfil-form"
              type="submit"
              variant="outline"
              size="icon"
              disabled={isSubmitting}
              title="Adicionar Perfil"
              className="rounded-sm border-2 border-border shadow-sm hover:bg-primary hover:text-primary-foreground hover:border-primary transition-colors disabled:opacity-50"
            >
              {isSubmitting ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Save className="h-4 w-4" />
              )}
            </Button>
          </motion.div>

          {/* Separador visual (linha vertical) */}
          <div className="w-px h-6 bg-border mx-1" />

          {/* Botão Cancelar */}
          <Link href="/hardware">
            <motion.div whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}>
              <Button variant="outline" className="gap-2 rounded-sm border-2 border-border shadow-sm font-bold uppercase tracking-wider text-xs hover:bg-secondary">
                <ArrowLeft className="h-4 w-4" /> Cancelar
              </Button>
            </motion.div>
          </Link>
        </div>
      </header>

      {/* Janela de Configuração (Estilo UI Retro) */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="border-2 border-border rounded-sm bg-card overflow-hidden shadow-sm relative"
      >
        {/* Barra superior estilo janela */}
        <div className="h-8 border-b-2 border-border bg-muted/50 flex items-center justify-between px-4">
          <span className="text-[10px] font-mono font-bold uppercase tracking-widest text-muted-foreground">
            create_profile.cfg
          </span>
          <div className="flex gap-1.5">
            <div className="w-1.5 h-1.5 rounded-full bg-border" />
            <div className="w-1.5 h-1.5 rounded-full bg-border" />
            <div className="w-1.5 h-1.5 rounded-full bg-border" />
          </div>
        </div>

        {/* Grid de Fundo Sutil */}
        <div className="absolute inset-0 opacity-[0.02] pointer-events-none mt-8" style={{ backgroundImage: "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)", backgroundSize: "16px 16px" }} />

        {/* Formulário Conectado via ID */}
        <form id="perfil-form" onSubmit={handleSubmit} className="relative z-10">
          <div className="p-6 md:p-8 space-y-8">

            {/* Input Nome */}
            <div className="space-y-3">
              <Label className="font-bold text-xs uppercase tracking-wider text-muted-foreground flex items-center gap-2">
                <Server className="h-4 w-4 text-primary" /> Profile Name
              </Label>
              <Input
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="Ex: Raspberry Pi 5"
                className="rounded-sm border-2 border-border bg-background/50 font-mono focus-visible:ring-primary/50 focus-visible:border-primary transition-colors h-11"
              />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              {/* Input CPU */}
              <div className="space-y-3">
                <Label className="font-bold text-xs uppercase tracking-wider text-muted-foreground flex items-center gap-2">
                  <Cpu className="h-4 w-4 text-primary" /> Compute (vCPUs)
                </Label>
                <Input
                  required
                  type="number"
                  min="1"
                  value={vcpus}
                  onChange={(e) => setVcpus(e.target.value)}
                  placeholder="Ex: 4"
                  className="rounded-sm border-2 border-border bg-background/50 font-mono focus-visible:ring-primary/50 focus-visible:border-primary transition-colors h-11"
                />
              </div>

              {/* Input RAM */}
              <div className="space-y-3">
                <Label className="font-bold text-xs uppercase tracking-wider text-muted-foreground flex items-center gap-2">
                  <MemoryStick className="h-4 w-4 text-primary" /> Memory (RAM)
                </Label>
                <div className="flex gap-2">
                  <Input
                    required
                    type="number"
                    step="any"
                    min="0.1"
                    value={ram}
                    onChange={(e) => setRam(e.target.value)}
                    placeholder="Ex: 8"
                    className="flex-1 rounded-sm border-2 border-border bg-background/50 font-mono focus-visible:ring-primary/50 focus-visible:border-primary transition-colors h-11"
                  />
                  <Select value={ramUnit} onValueChange={(v: "GB" | "MB") => setRamUnit(v)}>
                    <SelectTrigger className="w-[100px] rounded-sm border-2 border-border bg-background/50 font-mono font-bold focus:ring-primary/50 focus:border-primary h-11">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent className="rounded-sm border-2 border-border font-mono">
                      <SelectItem value="GB">GB</SelectItem>
                      <SelectItem value="MB">MB</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </div>
          </div>
        </form>
      </motion.div>
    </motion.div>
  );
}