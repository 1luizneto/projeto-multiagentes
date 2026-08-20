"use client";

import React, { useState, useEffect, useMemo } from "react";
import { toast } from "sonner";
import {
  Plus,
  Search,
  Filter,
  LayoutGrid,
  List as ListIcon,
  TerminalSquare,
} from "lucide-react";
import { motion, type Variants } from "framer-motion";

import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { IsoModel } from "@/components/iso-model";
import { PromptItem, CreatePromptDTO, PromptType } from "@/types/prompt";
import { promptService } from "@/lib/services/prompt-service";
import { PromptTable } from "@/components/prompts/prompt-table";
import { PromptFormDialog } from "@/components/prompts/prompt-form-dialog";
import { PromptViewDialog } from "@/components/prompts/prompt-view-dialog";

const containerVariants: Variants = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.08 } },
};

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 16 },
  show: { opacity: 1, y: 0, transition: { type: "spring", stiffness: 260, damping: 20 } },
};

export default function PromptsManagementPage() {
  const [prompts, setPrompts] = useState<PromptItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<PromptType | "ALL">("ALL");
  const [statusFilter, setStatusFilter] = useState<"ALL" | "ACTIVE" | "INACTIVE">("ALL");
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [isFormOpen, setIsFormOpen] = useState(false);
  const [editingPrompt, setEditingPrompt] = useState<PromptItem | null>(null);
  const [viewingPrompt, setViewingPrompt] = useState<PromptItem | null>(null);
  const [isViewOpen, setIsViewOpen] = useState(false);

  const loadPrompts = async () => {
    try {
      setIsLoading(true);
      const data = await promptService.getPrompts();
      setPrompts(data);
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Erro ao carregar prompts.");
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    loadPrompts();
  }, []);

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

  const handleCreateNew = () => {
    setEditingPrompt(null);
    setIsFormOpen(true);
  };

  const handleFormSubmit = async (dto: CreatePromptDTO) => {
    if (editingPrompt) {
      await promptService.updatePrompt(editingPrompt.id, dto);
      toast.success(`Prompt "${dto.label}" atualizado.`);
    } else {
      await promptService.createPrompt(dto);
      toast.success(`Prompt "${dto.label}" cadastrado.`);
    }
    await loadPrompts();
  };

  const handleDelete = async (id: string) => {
    if (!confirm("Excluir este prompt?")) return;
    try {
      await promptService.deletePrompt(id);
      toast.success("Prompt removido.");
      await loadPrompts();
    } catch {
      toast.error("Erro ao remover prompt.");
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
            <TerminalSquare className="h-8 w-8 text-primary" />
            PROMPTS
          </h1>
          <p className="mt-1 font-mono text-sm font-medium uppercase tracking-wider text-muted-foreground">
            Biblioteca de instruções de teste
          </p>
        </div>
        <div className="flex items-center gap-3">
          <div className="flex items-center rounded-sm border border-border bg-secondary p-1 shadow-sm">
            <Button
              variant={viewMode === "list" ? "default" : "ghost"}
              size="icon"
              className="h-8 w-8 rounded-sm"
              onClick={() => setViewMode("list")}
            >
              <ListIcon className="h-4 w-4" />
            </Button>
            <Button
              variant={viewMode === "grid" ? "default" : "ghost"}
              size="icon"
              className="h-8 w-8 rounded-sm"
              onClick={() => setViewMode("grid")}
            >
              <LayoutGrid className="h-4 w-4" />
            </Button>
          </div>
          <Button
            onClick={handleCreateNew}
            className="gap-2 rounded-sm border-2 border-primary text-xs font-bold uppercase tracking-wider"
          >
            <Plus className="h-4 w-4" /> Novo prompt
          </Button>
        </div>
      </header>

      <div className="flex flex-col items-center justify-between gap-3 rounded-sm border border-border bg-card p-3 sm:flex-row">
        <div className="relative w-full sm:w-80">
          <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            placeholder="Buscar rótulo ou conteúdo..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="rounded-sm pl-9 font-mono text-xs"
          />
        </div>
        <div className="flex w-full items-center gap-3 sm:w-auto">
          <span className="hidden items-center gap-1.5 font-mono text-[10px] uppercase tracking-widest text-muted-foreground sm:flex">
            <Filter className="h-3.5 w-3.5" /> Filtros
          </span>
          <Select value={typeFilter} onValueChange={(val: PromptType | "ALL") => setTypeFilter(val)}>
            <SelectTrigger className="h-9 w-36 rounded-sm font-mono text-xs">
              <SelectValue placeholder="Tipo" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">Todos os tipos</SelectItem>
              <SelectItem value="TEXT">Textual</SelectItem>
              <SelectItem value="MULTIMODAL">Multimodal</SelectItem>
            </SelectContent>
          </Select>
          <Select
            value={statusFilter}
            onValueChange={(val: "ALL" | "ACTIVE" | "INACTIVE") => setStatusFilter(val)}
          >
            <SelectTrigger className="h-9 w-36 rounded-sm font-mono text-xs">
              <SelectValue placeholder="Status" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">Todos</SelectItem>
              <SelectItem value="ACTIVE">Ativos</SelectItem>
              <SelectItem value="INACTIVE">Inativos</SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <Skeleton key={i} className="aspect-video w-full rounded-sm" />
          ))}
        </div>
      ) : filteredPrompts.length === 0 ? (
        <div className="rounded-sm border-2 border-dashed border-border bg-secondary/10 py-20 text-center">
          <p className="font-mono text-muted-foreground">&gt; 0 prompts_found.log</p>
        </div>
      ) : viewMode === "grid" ? (
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-1 gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3"
        >
          {filteredPrompts.map((prompt) => (
            <motion.button
              key={prompt.id}
              type="button"
              variants={itemVariants}
              onClick={() => {
                setViewingPrompt(prompt);
                setIsViewOpen(true);
              }}
              className="group relative block h-full cursor-pointer text-left"
            >
              <div className="absolute inset-[-16px] z-0 scale-95 rounded-lg border border-border/50 bg-secondary/60 opacity-0 transition-all duration-300 group-hover:scale-100 group-hover:opacity-100" />
              <div className="relative z-10 flex flex-col gap-4">
                <div className="relative flex aspect-video flex-col overflow-hidden rounded-sm border border-border bg-card shadow-sm transition-colors group-hover:border-primary/50">
                  <div className="flex h-6 items-center justify-between border-b border-border bg-muted/50 px-3">
                    <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                      {prompt.label.toLowerCase().replace(/\s+/g, "-")}.cmd
                    </span>
                    <span className="font-mono text-[9px] uppercase tracking-wider text-muted-foreground">
                      {prompt.type === "MULTIMODAL" ? "VLM" : "SLM"}
                    </span>
                  </div>
                  <div className="relative flex-1 bg-background">
                    <div
                      className="absolute inset-0 opacity-[0.03]"
                      style={{
                        backgroundImage:
                          "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)",
                        backgroundSize: "16px 16px",
                      }}
                    />
                    <IsoModel variant="terminal" size="md" />
                  </div>
                </div>
                <div>
                  <h3 className="text-sm font-bold leading-tight group-hover:text-primary">
                    {prompt.label}
                  </h3>
                  <p className="mt-1 line-clamp-2 font-mono text-[11px] text-muted-foreground">
                    {prompt.text}
                  </p>
                </div>
              </div>
            </motion.button>
          ))}
        </motion.div>
      ) : (
        <PromptTable
          prompts={filteredPrompts}
          onView={(p) => {
            setViewingPrompt(p);
            setIsViewOpen(true);
          }}
          onEdit={(p) => {
            setEditingPrompt(p);
            setIsFormOpen(true);
          }}
          onDelete={handleDelete}
          onDuplicate={async (id) => {
            await promptService.duplicatePrompt(id);
            await loadPrompts();
          }}
          onToggleActive={async (p) => {
            await promptService.updatePrompt(p.id, { is_active: !p.is_active });
            await loadPrompts();
          }}
        />
      )}

      <PromptFormDialog
        open={isFormOpen}
        onOpenChange={setIsFormOpen}
        promptToEdit={editingPrompt}
        onSubmit={handleFormSubmit}
      />
      <PromptViewDialog prompt={viewingPrompt} open={isViewOpen} onOpenChange={setIsViewOpen} />
    </motion.div>
  );
}
