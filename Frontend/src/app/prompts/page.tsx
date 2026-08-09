"use client";

import React, { useState, useEffect, useMemo } from "react";
import Link from "next/link";
import { toast } from "sonner";
import {
  FileText,
  Plus,
  Search,
  Filter,
  ImageIcon,
  CheckCircle2,
  ListFilter,
  ArrowLeft,
  RefreshCw,
  Sparkles,
} from "lucide-react";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ThemeToggle } from "@/components/theme-toggle";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

import { PromptItem, CreatePromptDTO, PromptType } from "@/types/prompt";
import { promptService } from "@/lib/services/prompt-service";
import { PromptTable } from "@/components/prompts/prompt-table";
import { PromptFormDialog } from "@/components/prompts/prompt-form-dialog";
import { PromptViewDialog } from "@/components/prompts/prompt-view-dialog";

export default function PromptsManagementPage() {
  const [prompts, setPrompts] = useState<PromptItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Filtros
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<PromptType | "ALL">("ALL");
  const [statusFilter, setStatusFilter] = useState<"ALL" | "ACTIVE" | "INACTIVE">("ALL");

  // Modais
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingPrompt, setEditingPrompt] = useState<PromptItem | null>(null);
  const [viewingPrompt, setViewingPrompt] = useState<PromptItem | null>(null);
  const [isViewOpen, setIsViewOpen] = useState(false);

  const loadPrompts = async () => {
    try {
      setIsLoading(true);
      const data = await promptService.getPrompts();
      setPrompts(data);
    } catch (err: any) {
      toast.error(err?.message || "Erro ao carregar lista de prompts.");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadPrompts();
  }, []);

  // Prompts Filtrados
  const filteredPrompts = useMemo(() => {
    return prompts.filter((p) => {
      const matchesSearch =
        !search ||
        p.label.toLowerCase().includes(search.toLowerCase()) ||
        p.text.toLowerCase().includes(search.toLowerCase());

      const matchesType = typeFilter === "ALL" || p.type === typeFilter;

      const matchesStatus =
        statusFilter === "ALL" ||
        (statusFilter === "ACTIVE" && p.is_active) ||
        (statusFilter === "INACTIVE" && !p.is_active);

      return matchesSearch && matchesType && matchesStatus;
    });
  }, [prompts, search, typeFilter, statusFilter]);

  // Estatísticas Rápidas
  const stats = useMemo(() => {
    const total = prompts.length;
    const textCount = prompts.filter((p) => p.type === "TEXT").length;
    const multimodalCount = prompts.filter((p) => p.type === "MULTIMODAL").length;
    const activeCount = prompts.filter((p) => p.is_active).length;
    return { total, textCount, multimodalCount, activeCount };
  }, [prompts]);

  // Handlers de Ação
  const handleCreateNew = () => {
    setEditingPrompt(null);
    setIsFormOpen(true);
  };

  const handleEdit = (prompt: PromptItem) => {
    setEditingPrompt(prompt);
    setIsFormOpen(true);
  };

  const handleView = (prompt: PromptItem) => {
    setViewingPrompt(prompt);
    setIsViewOpen(true);
  };

  const handleFormSubmit = async (dto: CreatePromptDTO) => {
    if (editingPrompt) {
      await promptService.updatePrompt(editingPrompt.id, dto);
      toast.success(`Prompt "${dto.label}" atualizado com sucesso!`);
    } else {
      await promptService.createPrompt(dto);
      toast.success(`Novo prompt "${dto.label}" cadastrado com sucesso!`);
    }
    await loadPrompts();
  };

  const handleDelete = async (id: string) => {
    if (confirm("Tem certeza que deseja excluir este prompt?")) {
      try {
        await promptService.deletePrompt(id);
        toast.success("Prompt removido com sucesso.");
        await loadPrompts();
      } catch (err: any) {
        toast.error("Erro ao remover prompt.");
      }
    }
  };

  const handleDuplicate = async (id: string) => {
    try {
      const duplicated = await promptService.duplicatePrompt(id);
      toast.success(`Prompt duplicado como "${duplicated.label}"!`);
      await loadPrompts();
    } catch (err: any) {
      toast.error(err?.message || "Erro ao duplicar prompt.");
    }
  };

  const handleToggleActive = async (prompt: PromptItem) => {
    try {
      const updated = await promptService.updatePrompt(prompt.id, {
        is_active: !prompt.is_active,
      });
      toast.info(
        `Prompt "${updated.label}" foi ${updated.is_active ? "ativado" : "desativado"}.`
      );
      await loadPrompts();
    } catch (err: any) {
      toast.error("Erro ao alterar status do prompt.");
    }
  };

  return (
    <div className="min-h-screen bg-background text-foreground transition-colors duration-200">
      {/* Top Navbar */}
      <header className="border-b border-border bg-card/50 backdrop-blur-xs sticky top-0 z-10">
        <div className="container mx-auto px-4 sm:px-6 py-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link
              href="/"
              className="text-muted-foreground hover:text-foreground transition-colors p-1.5 rounded-lg hover:bg-muted"
            >
              <ArrowLeft className="h-5 w-5" />
            </Link>
            <div className="flex items-center gap-2">
              <div className="p-2 rounded-lg bg-primary/10 text-primary">
                <FileText className="h-5 w-5" />
              </div>
              <div>
                <h1 className="text-lg font-bold leading-none">Gerenciador de Prompts</h1>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Framework Edge Computing & LLM
                </p>
              </div>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={loadPrompts}
              className="h-8 gap-1 text-xs"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Atualizar
            </Button>
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="container mx-auto px-4 sm:px-6 py-6 space-y-6">
        {/* Header Hero Section */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 bg-gradient-to-r from-primary/10 via-card to-card p-6 rounded-2xl border border-border/80 shadow-xs">
          <div>
            <div className="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-primary/15 text-primary mb-2">
              <Sparkles className="h-3.5 w-3.5" /> US-06 Prompt Benchmark Suite
            </div>
            <h2 className="text-2xl font-extrabold tracking-tight">
              Biblioteca de Prompts de Teste
            </h2>
            <p className="text-sm text-muted-foreground mt-1 max-w-2xl">
              Gerencie e padronize os textos de instrução e mídias multimodais (VLM) utilizados nos experimentos de tempo de inferência e consumo de hardware edge.
            </p>
          </div>
          <Button onClick={handleCreateNew} size="lg" className="gap-2 shadow-md shrink-0">
            <Plus className="h-5 w-5" /> Novo Prompt
          </Button>
        </div>

        {/* Metric Cards Grid */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {/* Card Total */}
          <Card className="border-border shadow-2xs">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs font-medium text-muted-foreground">
                Total de Prompts
              </CardTitle>
              <FileText className="h-4 w-4 text-primary" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{stats.total}</div>
              <p className="text-[11px] text-muted-foreground mt-0.5">Cadastrados no sistema</p>
            </CardContent>
          </Card>

          {/* Card Textuais */}
          <Card className="border-border shadow-2xs">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs font-medium text-muted-foreground">
                Textuais (SLM)
              </CardTitle>
              <ListFilter className="h-4 w-4 text-cyan-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-cyan-600 dark:text-cyan-400">
                {stats.textCount}
              </div>
              <p className="text-[11px] text-muted-foreground mt-0.5">Prompts padrão de texto</p>
            </CardContent>
          </Card>

          {/* Card Multimodais */}
          <Card className="border-border shadow-2xs">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs font-medium text-muted-foreground">
                Multimodais (VLM)
              </CardTitle>
              <ImageIcon className="h-4 w-4 text-purple-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-purple-600 dark:text-purple-400">
                {stats.multimodalCount}
              </div>
              <p className="text-[11px] text-muted-foreground mt-0.5">Com imagem em Base64</p>
            </CardContent>
          </Card>

          {/* Card Ativos */}
          <Card className="border-border shadow-2xs">
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-xs font-medium text-muted-foreground">
                Prompts Ativos
              </CardTitle>
              <CheckCircle2 className="h-4 w-4 text-emerald-500" />
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold text-emerald-600 dark:text-emerald-400">
                {stats.activeCount}
              </div>
              <p className="text-[11px] text-muted-foreground mt-0.5">Habilitados para benchmark</p>
            </CardContent>
          </Card>
        </div>

        {/* Filters and Search Bar */}
        <div className="flex flex-col sm:flex-row items-center justify-between gap-3 bg-card p-4 rounded-xl border border-border">
          {/* Input de Busca */}
          <div className="relative w-full sm:w-80">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-muted-foreground" />
            <Input
              placeholder="Buscar por rótulo ou conteúdo..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="pl-9 text-xs"
            />
          </div>

          {/* Seletor de Tipo e Status */}
          <div className="flex items-center gap-3 w-full sm:w-auto">
            <div className="flex items-center gap-1.5 text-xs text-muted-foreground shrink-0">
              <Filter className="h-3.5 w-3.5" /> Filtros:
            </div>

            {/* Tipo */}
            <Select
              value={typeFilter}
              onValueChange={(val: any) => setTypeFilter(val)}
            >
              <SelectTrigger className="h-9 text-xs w-36">
                <SelectValue placeholder="Tipo" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">Todos os Tipos</SelectItem>
                <SelectItem value="TEXT">📝 Textual</SelectItem>
                <SelectItem value="MULTIMODAL">🖼️ Multimodal</SelectItem>
              </SelectContent>
            </Select>

            {/* Status */}
            <Select
              value={statusFilter}
              onValueChange={(val: any) => setStatusFilter(val)}
            >
              <SelectTrigger className="h-9 text-xs w-36">
                <SelectValue placeholder="Status" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">Todos Status</SelectItem>
                <SelectItem value="ACTIVE">⚡ Apenas Ativos</SelectItem>
                <SelectItem value="INACTIVE">💤 Apenas Inativos</SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        {/* Prompt Table Container */}
        {isLoading ? (
          <div className="space-y-3">
            <Skeleton className="h-12 w-full rounded-xl" />
            <Skeleton className="h-16 w-full rounded-xl" />
            <Skeleton className="h-16 w-full rounded-xl" />
            <Skeleton className="h-16 w-full rounded-xl" />
          </div>
        ) : (
          <PromptTable
            prompts={filteredPrompts}
            onView={handleView}
            onEdit={handleEdit}
            onDelete={handleDelete}
            onDuplicate={handleDuplicate}
            onToggleActive={handleToggleActive}
          />
        )}
      </main>

      {/* Modal Formulário (Criar / Editar) */}
      <PromptFormDialog
        open={isFormOpen}
        onOpenChange={setIsFormOpen}
        promptToEdit={editingPrompt}
        onSubmit={handleFormSubmit}
      />

      {/* Modal Visualização */}
      <PromptViewDialog
        prompt={viewingPrompt}
        open={isViewOpen}
        onOpenChange={setIsViewOpen}
      />
    </div>
  );
}
