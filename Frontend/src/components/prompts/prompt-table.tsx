"use client";

import React from "react";
import {
  Copy,
  Edit3,
  Trash2,
  Eye,
  CopyPlus,
  FileText,
  ImageIcon,
  Check,
  Power,
} from "lucide-react";
import { toast } from "sonner";

import { PromptItem } from "@/types/prompt";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { estimateTokenCount } from "@/lib/utils/image-converter";

interface PromptTableProps {
  prompts: PromptItem[];
  onView: (prompt: PromptItem) => void;
  onEdit: (prompt: PromptItem) => void;
  onDelete: (id: string) => void;
  onDuplicate: (id: string) => void;
  onToggleActive: (prompt: PromptItem) => void;
}

export function PromptTable({
  prompts,
  onView,
  onEdit,
  onDelete,
  onDuplicate,
  onToggleActive,
}: PromptTableProps) {
  const [copiedId, setCopiedId] = React.useState<string | null>(null);

  const handleCopyText = (prompt: PromptItem) => {
    navigator.clipboard.writeText(prompt.text);
    setCopiedId(prompt.id);
    toast.success(`Texto do prompt "${prompt.label}" copiado!`);
    setTimeout(() => setCopiedId(null), 2000);
  };

  if (prompts.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center p-12 text-center border border-dashed border-border rounded-xl bg-card">
        <FileText className="h-12 w-12 text-muted-foreground/50 mb-3" />
        <h3 className="text-base font-semibold">Nenhum prompt encontrado</h3>
        <p className="text-sm text-muted-foreground mt-1 max-w-sm">
          Crie um novo prompt de teste ou ajuste os filtros de busca para visualizar os registros.
        </p>
      </div>
    );
  }

  return (
    <div className="overflow-x-auto rounded-xl border border-border bg-card shadow-xs">
      <table className="w-full text-left text-sm">
        <thead className="bg-muted/50 text-xs font-semibold text-muted-foreground uppercase border-b border-border">
          <tr>
            <th scope="col" className="px-4 py-3.5">
              Rótulo & Tipo
            </th>
            <th scope="col" className="px-4 py-3.5">
              Conteúdo do Prompt
            </th>
            <th scope="col" className="px-4 py-3.5">
              Tokens Est.
            </th>
            <th scope="col" className="px-4 py-3.5">
              Status
            </th>
            <th scope="col" className="px-4 py-3.5 text-right">
              Ações
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {prompts.map((prompt) => {
            const tokens = estimateTokenCount(prompt.text);
            const isCopied = copiedId === prompt.id;

            return (
              <tr
                key={prompt.id}
                className="hover:bg-muted/30 transition-colors group"
              >
                {/* Rótulo & Tipo */}
                <td className="px-4 py-3.5 align-top">
                  <div className="flex flex-col gap-1">
                    <span className="font-semibold text-foreground group-hover:text-primary transition-colors">
                      {prompt.label}
                    </span>
                    <div className="flex items-center gap-1.5">
                      {prompt.type === "MULTIMODAL" ? (
                        <Badge variant="purple" className="gap-1 text-[11px]">
                          <ImageIcon className="h-3 w-3" /> Multimodal
                        </Badge>
                      ) : (
                        <Badge variant="cyan" className="gap-1 text-[11px]">
                          <FileText className="h-3 w-3" /> Textual
                        </Badge>
                      )}
                      {prompt.image_format && (
                        <Badge variant="outline" className="text-[10px]">
                          {prompt.image_format}
                        </Badge>
                      )}
                    </div>
                  </div>
                </td>

                {/* Conteúdo do Prompt (Snippet) */}
                <td className="px-4 py-3.5 align-top max-w-md">
                  <p className="text-xs text-muted-foreground line-clamp-2 font-mono bg-muted/20 p-2 rounded border border-border/50">
                    {prompt.text}
                  </p>
                  {prompt.expected_response && (
                    <span className="text-[11px] text-emerald-600 dark:text-emerald-400 mt-1 block truncate">
                      ✓ Com Ground-Truth definido
                    </span>
                  )}
                </td>

                {/* Tokens Estimados */}
                <td className="px-4 py-3.5 align-top whitespace-nowrap">
                  <Badge variant="secondary" className="font-normal text-xs">
                    ~{tokens} tokens
                  </Badge>
                  <span className="text-[11px] text-muted-foreground block mt-0.5">
                    {prompt.text.length} chars
                  </span>
                </td>

                {/* Status */}
                <td className="px-4 py-3.5 align-top whitespace-nowrap">
                  <button
                    onClick={() => onToggleActive(prompt)}
                    className="cursor-pointer focus:outline-none"
                    title="Clique para alterar status"
                  >
                    {prompt.is_active ? (
                      <Badge variant="success" className="gap-1 cursor-pointer">
                        <Power className="h-3 w-3" /> Ativo
                      </Badge>
                    ) : (
                      <Badge variant="outline" className="gap-1 text-muted-foreground cursor-pointer">
                        <Power className="h-3 w-3" /> Inativo
                      </Badge>
                    )}
                  </button>
                </td>

                {/* Ações */}
                <td className="px-4 py-3.5 align-top text-right whitespace-nowrap">
                  <div className="flex items-center justify-end gap-1">
                    {/* Botão Copiar */}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => handleCopyText(prompt)}
                      title="Copiar texto do prompt"
                      className="h-8 w-8 p-0"
                    >
                      {isCopied ? (
                        <Check className="h-4 w-4 text-emerald-500" />
                      ) : (
                        <Copy className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                      )}
                    </Button>

                    {/* Visualizar */}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onView(prompt)}
                      title="Visualizar Detalhes"
                      className="h-8 w-8 p-0"
                    >
                      <Eye className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                    </Button>

                    {/* Duplicar */}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onDuplicate(prompt.id)}
                      title="Duplicar Prompt"
                      className="h-8 w-8 p-0"
                    >
                      <CopyPlus className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                    </Button>

                    {/* Editar */}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onEdit(prompt)}
                      title="Editar Prompt"
                      className="h-8 w-8 p-0"
                    >
                      <Edit3 className="h-4 w-4 text-muted-foreground hover:text-foreground" />
                    </Button>

                    {/* Excluir */}
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => onDelete(prompt.id)}
                      title="Excluir Prompt"
                      className="h-8 w-8 p-0 text-red-500 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-950/30"
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
