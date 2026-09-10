"use client";

import React, { useState, useEffect, useMemo } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  Plus,
  Search,
  Filter,
  LayoutGrid,
  List as ListIcon,
  TerminalSquare,
  FileText,
  ImageIcon,
  Edit,
  Trash2,
  CheckCircle2,
} from "lucide-react";
import { motion, AnimatePresence, type Variants } from "framer-motion";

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
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { IsoModel } from "@/components/iso-model";
import { PromptItem, PromptType } from "@/types/prompt";
import { promptService } from "@/lib/services/prompt-service";
import { usePersistentState } from "@/hooks/use-persistent-state";

const containerVariants: Variants = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.06 } },
};

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 12 },
  show: { opacity: 1, y: 0, transition: { type: "spring", stiffness: 260, damping: 20 } },
};

export default function PromptsManagementPage() {
  const router = useRouter();
  const [prompts, setPrompts] = useState<PromptItem[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<PromptType | "ALL">("ALL");
  const [viewMode, setViewMode] = usePersistentState<"grid" | "list">("viewMode:prompts", "grid");

  // AlertDialog delete state
  const [deletePromptId, setDeletePromptId] = useState<string | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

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
      return matchesSearch && matchesType;
    });
  }, [prompts, search, typeFilter]);

  const confirmDelete = async () => {
    if (!deletePromptId) return;
    try {
      setIsDeleting(true);
      await promptService.deletePrompt(deletePromptId);
      toast.success("Prompt removido com sucesso.");
      setDeletePromptId(null);
      await loadPrompts();
    } catch {
      toast.error("Erro ao remover prompt.");
    } finally {
      setIsDeleting(false);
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
            onClick={() => router.push("/prompts/novo")}
            className="gap-2 rounded-sm border-2 border-primary font-mono text-xs font-bold uppercase tracking-wider shadow-sm"
          >
            <Plus className="h-4 w-4" /> NEW PROMPT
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
            <SelectTrigger className="h-9 w-40 rounded-sm font-mono text-xs">
              <SelectValue placeholder="Tipo" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">Todos os tipos</SelectItem>
              <SelectItem value="TEXT">
                <span className="flex items-center gap-1.5">
                  <FileText className="h-3.5 w-3.5" /> Textual
                </span>
              </SelectItem>
              <SelectItem value="MULTIMODAL">
                <span className="flex items-center gap-1.5">
                  <ImageIcon className="h-3.5 w-3.5" /> Multimodal
                </span>
              </SelectItem>
            </SelectContent>
          </Select>
        </div>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <Skeleton key={i} className="aspect-video w-full rounded-sm bg-muted/60" />
          ))}
        </div>
      ) : filteredPrompts.length === 0 ? (
        <div className="rounded-sm border-2 border-dashed border-border bg-secondary/10 py-20 text-center">
          <p className="font-mono text-xs text-muted-foreground">Nenhum prompt registrado.</p>
        </div>
      ) : (
        <AnimatePresence mode="wait">
          {viewMode === "grid" ? (
            <motion.div
              key="grid-view"
              variants={containerVariants}
              initial="hidden"
              animate="show"
              exit={{ opacity: 0, scale: 0.98, transition: { duration: 0.15 } }}
              className="grid grid-cols-1 gap-x-6 gap-y-10 sm:grid-cols-2 lg:grid-cols-3"
            >
              {filteredPrompts.map((prompt) => (
                <motion.div
                  key={prompt.id}
                  variants={itemVariants}
                  onClick={() => router.push(`/prompts/${prompt.id}`)}
                  className="group relative block h-full cursor-pointer text-left"
                >
                  <div className="absolute inset-[-16px] z-0 scale-95 rounded-lg border border-border/50 bg-secondary/60 opacity-0 transition-all duration-300 group-hover:scale-100 group-hover:opacity-100" />
                  <div className="relative z-10 flex flex-col gap-4">
                    <div className="relative flex aspect-video flex-col overflow-hidden rounded-sm border border-border bg-card shadow-sm transition-colors group-hover:border-primary/50">
                      
                      {/* Miniatura Hover com pergunta e gabarito */}
                      <div className="absolute inset-0 z-20 flex flex-col justify-center bg-card/95 p-4 opacity-0 backdrop-blur-sm transition-opacity duration-300 group-hover:opacity-100 font-mono">
                        <span className="mb-1 text-[9px] uppercase tracking-widest text-primary font-bold">
                          Pergunta:
                        </span>
                        <p className="mb-2 line-clamp-2 text-xs font-medium text-foreground">
                          {prompt.text}
                        </p>
                        <span className="mb-1 text-[9px] uppercase tracking-widest text-emerald-500 font-bold">
                          Gabarito:
                        </span>
                        <p className="line-clamp-2 text-xs text-muted-foreground">
                          {prompt.expected_response || "Sem gabarito"}
                        </p>
                      </div>

                      <div className="flex h-6 items-center justify-between border-b border-border bg-muted/50 px-3">
                        <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                          {prompt.label.toLowerCase().replace(/\s+/g, "-")}.cmd
                        </span>
                        <div className="flex items-center gap-1.5 text-muted-foreground">
                          {prompt.type === "MULTIMODAL" ? (
                            <ImageIcon className="h-3 w-3 text-primary" />
                          ) : (
                            <FileText className="h-3 w-3" />
                          )}
                        </div>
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
                      <h3 className="text-sm font-bold leading-tight group-hover:text-primary transition-colors">
                        {prompt.label}
                      </h3>
                      <p className="mt-1 line-clamp-2 font-mono text-[11px] text-muted-foreground">
                        {prompt.text}
                      </p>
                    </div>
                  </div>
                </motion.div>
              ))}
            </motion.div>
          ) : (
            <motion.div
              key="list-view"
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.98, transition: { duration: 0.15 } }}
              className="overflow-hidden rounded-sm border border-border bg-card shadow-sm"
            >
              <div className="flex h-8 items-center border-b border-border bg-muted/50 px-4">
                <span className="font-mono text-[10px] font-bold uppercase tracking-widest text-muted-foreground">
                  prompts_library.tbl
                </span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left font-mono text-xs">
                  <thead className="border-b border-border bg-muted/30 text-[10px] uppercase tracking-wider text-muted-foreground">
                    <tr>
                      <th className="px-4 py-3">Rótulo</th>
                      <th className="px-4 py-3">Tipo</th>
                      <th className="px-4 py-3">Pergunta / Instrução</th>
                      <th className="px-4 py-3">Gabarito (Ground-Truth)</th>
                      <th className="px-4 py-3 text-right">Ações</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/50">
                    {filteredPrompts.map((prompt) => (
                      <tr
                        key={prompt.id}
                        onClick={() => router.push(`/prompts/${prompt.id}`)}
                        className="cursor-pointer transition-colors hover:bg-secondary/40"
                      >
                        <td className="px-4 py-3 font-bold text-foreground">{prompt.label}</td>
                        <td className="px-4 py-3 text-muted-foreground">
                          <span className="flex items-center gap-1.5 text-[11px] uppercase">
                            {prompt.type === "MULTIMODAL" ? (
                              <>
                                <ImageIcon className="h-3.5 w-3.5 text-primary" /> Multimodal
                              </>
                            ) : (
                              <>
                                <FileText className="h-3.5 w-3.5 text-muted-foreground" /> Textual
                              </>
                            )}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-muted-foreground max-w-xs truncate">
                          <span className="line-clamp-1 font-mono">{prompt.text}</span>
                        </td>
                        <td className="px-4 py-3 text-muted-foreground max-w-xs truncate">
                          <span className="line-clamp-1 font-mono">{prompt.expected_response || "—"}</span>
                        </td>
                        <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                          <div className="flex justify-end gap-1">
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-7 w-7 rounded-sm text-muted-foreground hover:text-foreground"
                              onClick={() => router.push(`/prompts/${prompt.id}`)}
                            >
                              <Edit className="h-3.5 w-3.5" />
                            </Button>
                            <Button
                              variant="ghost"
                              size="icon"
                              className="h-7 w-7 rounded-sm text-muted-foreground hover:text-destructive hover:bg-destructive/10"
                              onClick={() => setDeletePromptId(prompt.id)}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      )}

      {/* AlertDialog de Confirmação de Exclusão */}
      <AlertDialog open={!!deletePromptId} onOpenChange={(open) => !open && setDeletePromptId(null)}>
        <AlertDialogContent className="font-mono">
          <AlertDialogHeader>
            <AlertDialogTitle>Excluir este prompt?</AlertDialogTitle>
            <AlertDialogDescription className="text-xs text-muted-foreground font-mono">
              Esta ação removerá o prompt da biblioteca permanentemente. Cópias já associadas a benchmarks executados continuarão preservadas no histórico.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={isDeleting} className="font-mono uppercase text-xs">
              Cancelar
            </AlertDialogCancel>
            <AlertDialogAction
              onClick={(e) => {
                e.preventDefault();
                confirmDelete();
              }}
              disabled={isDeleting}
              className="bg-destructive text-destructive-foreground hover:bg-destructive/90 font-mono uppercase text-xs"
            >
              {isDeleting ? "Excluindo..." : "Sim, excluir"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </motion.div>
  );
}