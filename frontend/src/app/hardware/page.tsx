"use client";

import React, { useState, useEffect } from "react";
import { toast } from "sonner";
import { Cpu, Server, HardDrive, Info, Plus, HelpCircle } from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { ThemeToggle } from "@/components/theme-toggle";

// Interface para tipagem do Perfil de Hardware
interface HardwareProfile {
  id: string;
  name: string;
  vcpus: number;
  ram: number;
  ramUnit: "GB" | "MB";
}

export default function HardwareProfilesPage() {
  // Estados do Formulário
  const [name, setName] = useState("");
  const [vcpus, setVcpus] = useState("");
  const [ram, setRam] = useState("");
  const [ramUnit, setRamUnit] = useState<"GB" | "MB">("GB");

  // Estados de Carregamento e Dados simulados
  const [profiles, setProfiles] = useState<HardwareProfile[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Simulação de carregamento assíncrono (Lazy Loading / Skeleton)
  useEffect(() => {
    const timer = setTimeout(() => {
      setProfiles([
        {
          id: "1",
          name: "Raspberry Pi 4 (4GB)",
          vcpus: 4,
          ram: 4,
          ramUnit: "GB",
        },
        {
          id: "2",
          name: "NVIDIA Jetson Nano",
          vcpus: 4,
          ram: 4,
          ramUnit: "GB",
        },
        {
          id: "3",
          name: "Dispositivo Edge Antigo",
          vcpus: 2,
          ram: 512,
          ramUnit: "MB",
        },
      ]);
      setIsLoading(false);
    }, 2000); // 2 segundos de delay para ver o Skeleton em ação
    return () => clearTimeout(timer);
  }, []);

  // Submissão do Formulário
  const handleCreateProfile = (e: React.FormEvent) => {
    e.preventDefault();

    // Validações estritas para evitar dúvidas no usuário acadêmico
    if (!name.trim()) {
      toast.error("Erro de validação", {
        description: "O nome do perfil de hardware é obrigatório.",
      });
      return;
    }

    const vcpusNum = parseInt(vcpus);
    if (!vcpus || isNaN(vcpusNum) || vcpusNum <= 0) {
      toast.error("Erro de validação", {
        description: "Insira um número válido de vCPUs (maior que 0).",
      });
      return;
    }

    const ramNum = parseFloat(ram);
    if (!ram || isNaN(ramNum) || ramNum <= 0) {
      toast.error("Erro de validação", {
        description:
          "A quantidade de RAM deve ser um número válido maior que 0.",
      });
      return;
    }

    // Criação do novo perfil
    const newProfile: HardwareProfile = {
      id: Math.random().toString(),
      name,
      vcpus: vcpusNum,
      ram: ramNum,
      ramUnit,
    };

    setProfiles([newProfile, ...profiles]);
    toast.success("Perfil de Hardware criado!", {
      description: `O perfil "${name}" está pronto para ser usado nos benchmarks.`,
    });

    // Limpar formulário
    setName("");
    setVcpus("");
    setRam("");
  };

  return (
    <div className="min-h-screen p-6 md:p-12 max-w-7xl mx-auto space-y-8">
      {/* HEADER DA TELA */}
      <header className="flex justify-between items-start border-b border-border pb-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-foreground flex items-center gap-2">
            <Server className="h-8 w-8 text-primary" />
            Perfis de Hardware Edge
          </h1>
          <p className="text-muted-foreground mt-1">
            Configure as especificações dos dispositivos de borda para simulação
            de LLMs.
          </p>
        </div>
        <ThemeToggle />
      </header>

      {/* ALERTA INFORMATIVO (Foco em Letramento Digital / Acadêmicos) */}
      <Alert variant="default" className="bg-secondary/50 border-primary/20">
        <Info className="h-4 w-4 text-primary" />
        <AlertTitle className="font-semibold text-primary">
          Sobre os Perfis de Hardware
        </AlertTitle>
        <AlertDescription className="text-sm text-muted-foreground mt-1">
          Estes perfis definem as restrições computacionais nas quais os
          benchmarks de LLM serão executados. Certifique-se de alinhar estes
          dados com os dispositivos reais (ex: Raspberry Pi, Orange Pi, Jetson)
          que deseja estudar.
        </AlertDescription>
      </Alert>

      {/* GRID PRINCIPAL */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        {/* COLUNA 1: FORMULÁRIO (40% de largura no desktop) */}
        <div className="lg:col-span-5">
          <Card className="shadow-sm border-border bg-card">
            <CardHeader className="border-b border-border/50 pb-4">
              <CardTitle className="text-xl font-medium flex items-center gap-2 text-foreground">
                <Plus className="h-5 w-5 text-primary" />
                Criar Novo Perfil
              </CardTitle>
              <CardDescription>
                Insira as métricas exatas do hardware alvo.
              </CardDescription>
            </CardHeader>

            <form onSubmit={handleCreateProfile}>
              <CardContent className="space-y-5 pt-6">
                {/* CAMPO: NOME */}
                <div className="space-y-2">
                  <Label
                    htmlFor="name"
                    className="text-sm font-medium flex items-center gap-1.5"
                  >
                    Nome do Dispositivo
                    <span className="text-destructive">*</span>
                  </Label>
                  <Input
                    id="name"
                    placeholder="Ex: Raspberry Pi 5 - Borda Sala A"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    className="bg-background"
                  />
                  <p className="text-xs text-muted-foreground">
                    Um nome claro ajuda na identificação posterior nos
                    relatórios.
                  </p>
                </div>

                {/* CAMPO: vCPUs */}
                <div className="space-y-2">
                  <Label
                    htmlFor="vcpus"
                    className="text-sm font-medium flex items-center gap-1.5"
                  >
                    Número de vCPUs
                    <span className="text-destructive">*</span>
                  </Label>
                  <Input
                    id="vcpus"
                    type="number"
                    min="1"
                    placeholder="Ex: 4"
                    value={vcpus}
                    onChange={(e) => setVcpus(e.target.value)}
                    className="bg-background"
                  />
                  <p className="text-xs text-muted-foreground">
                    Quantidade de núcleos virtuais de processamento disponíveis.
                  </p>
                </div>

                {/* CAMPO: RAM (VALOR E UNIDADE JUNTO) */}
                <div className="space-y-2">
                  <Label
                    htmlFor="ram"
                    className="text-sm font-medium flex items-center gap-1.5"
                  >
                    Memória RAM Disponível
                    <span className="text-destructive">*</span>
                  </Label>
                  <div className="flex gap-2">
                    <div className="flex-1">
                      <Input
                        id="ram"
                        type="number"
                        step="any"
                        min="0.1"
                        placeholder="Ex: 8"
                        value={ram}
                        onChange={(e) => setRam(e.target.value)}
                        className="bg-background"
                      />
                    </div>
                    <div className="w-[100px]">
                      <Select
                        value={ramUnit}
                        onValueChange={(value: "GB" | "MB") =>
                          setRamUnit(value)
                        }
                      >
                        <SelectTrigger className="bg-background">
                          <SelectValue placeholder="Unidade" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="GB">GB</SelectItem>
                          <SelectItem value="MB">MB</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    Especifique o teto de memória RAM física do dispositivo de
                    borda.
                  </p>
                </div>
              </CardContent>

              <CardFooter className="border-t border-border/50 pt-4 bg-secondary/10 flex justify-end">
                <Button type="submit" className="w-full sm:w-auto font-medium">
                  Salvar Perfil
                </Button>
              </CardFooter>
            </form>
          </Card>
        </div>

        {/* COLUNA 2: LISTA DE PERFIS EXISTENTES (60% de largura no desktop) */}
        <div className="lg:col-span-7 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-medium text-foreground flex items-center gap-2">
              <Cpu className="h-5 w-5 text-muted-foreground" />
              Dispositivos Configurados ({profiles.length})
            </h2>
          </div>

          {/* ESTADO DE CARREGAMENTO (SKELETONS) */}
          {isLoading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <Card key={i} className="p-4 border-border/50">
                  <div className="flex items-center justify-between">
                    <div className="space-y-2 w-1/3">
                      <Skeleton className="h-5 w-full bg-muted" />
                      <Skeleton className="h-4 w-3/4 bg-muted" />
                    </div>
                    <div className="flex gap-4 w-1/4">
                      <Skeleton className="h-8 w-full bg-muted" />
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          ) : profiles.length === 0 ? (
            /* ESTADO VAZIO CASO NÃO TENHA NADA */
            <Card className="p-8 text-center border-dashed border-2 border-border bg-card/20">
              <HelpCircle className="h-8 w-8 text-muted-foreground mx-auto mb-2" />
              <p className="text-sm font-medium text-muted-foreground">
                Nenhum hardware cadastrado ainda.
              </p>
              <p className="text-xs text-muted-foreground/70 mt-1">
                Utilize o formulário ao lado para simular o seu primeiro
                dispositivo.
              </p>
            </Card>
          ) : (
            /* EXIBIÇÃO REAL DOS PERFIS */
            <div className="grid grid-cols-1 gap-3">
              {profiles.map((profile) => (
                <Card
                  key={profile.id}
                  className="hover:border-primary/40 transition-colors bg-card border-border shadow-sm"
                >
                  <CardContent className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <div>
                      <h3 className="font-semibold text-foreground text-base tracking-tight">
                        {profile.name}
                      </h3>
                      <p className="text-xs text-muted-foreground mt-0.5">
                        ID da simulação: #{profile.id.substring(0, 5)}
                      </p>
                    </div>

                    <div className="flex items-center gap-3 text-sm text-muted-foreground bg-secondary/40 px-3 py-1.5 border border-border/50">
                      <div className="flex items-center gap-1">
                        <Cpu className="h-3.5 w-3.5 text-primary/70" />
                        <span>
                          <strong>{profile.vcpus}</strong> vCPUs
                        </span>
                      </div>
                      <div className="h-3 w-px bg-border" />
                      <div className="flex items-center gap-1">
                        <HardDrive className="h-3.5 w-3.5 text-primary/70" />
                        <span>
                          <strong>{profile.ram}</strong> {profile.ramUnit}
                        </span>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
