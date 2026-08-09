"use client";

import React from "react";
import { Copy, Check, FileText, ImageIcon, Calendar, Hash } from "lucide-react";
import { toast } from "sonner";

import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { PromptItem } from "@/types/prompt";
import { estimateTokenCount } from "@/lib/utils/image-converter";

interface PromptViewDialogProps {
  prompt: PromptItem | null;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

export function PromptViewDialog({
  prompt,
  open,
  onOpenChange,
}: PromptViewDialogProps) {
  const [copied, setCopied] = React.useState(false);

  if (!prompt) return null;

  const tokens = estimateTokenCount(prompt.text);

  const handleCopy = () => {
    navigator.clipboard.writeText(prompt.text);
    setCopied(true);
    toast.success("Texto do prompt copiado!");
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogHeader>
        <div className="flex items-center gap-2 mb-1">
          <DialogTitle className="text-xl font-bold">{prompt.label}</DialogTitle>
          {prompt.type === "MULTIMODAL" ? (
            <Badge variant="purple">Multimodal</Badge>
          ) : (
            <Badge variant="cyan">Textual</Badge>
          )}
          {prompt.is_active ? (
            <Badge variant="success">Ativo</Badge>
          ) : (
            <Badge variant="outline">Inativo</Badge>
          )}
        </div>
        <DialogDescription className="text-xs text-muted-foreground flex items-center gap-4">
          <span className="flex items-center gap-1">
            <Hash className="h-3 w-3" /> ID: {prompt.id.substring(0, 8)}...
          </span>
          {prompt.created_at && (
            <span className="flex items-center gap-1">
              <Calendar className="h-3 w-3" /> Criado em:{" "}
              {new Date(prompt.created_at).toLocaleDateString("pt-BR")}
            </span>
          )}
        </DialogDescription>
      </DialogHeader>

      <div className="space-y-4 py-2">
        {/* Texto do Prompt */}
        <div>
          <div className="flex items-center justify-between mb-1.5">
            <h4 className="text-xs font-semibold text-muted-foreground uppercase tracking-wider flex items-center gap-1">
              <FileText className="h-3.5 w-3.5" /> Conteúdo do Prompt
            </h4>
            <div className="flex items-center gap-2">
              <Badge variant="outline" className="text-[11px] font-normal">
                ~{tokens} tokens est. ({prompt.text.length} chars)
              </Badge>
              <Button
                variant="outline"
                size="sm"
                onClick={handleCopy}
                className="h-7 text-xs gap-1"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-500" /> Copiado
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" /> Copiar Texto
                  </>
                )}
              </Button>
            </div>
          </div>
          <div className="bg-muted/30 p-3.5 rounded-lg border border-border font-mono text-xs leading-relaxed whitespace-pre-wrap max-h-48 overflow-y-auto">
            {prompt.text}
          </div>
        </div>

        {/* Resposta Esperada (Ground-Truth) */}
        {prompt.expected_response && (
          <div>
            <h4 className="text-xs font-semibold text-emerald-600 dark:text-emerald-400 uppercase tracking-wider mb-1.5">
              Resposta Esperada (Ground-Truth)
            </h4>
            <div className="bg-emerald-500/10 border border-emerald-500/20 text-emerald-950 dark:text-emerald-200 p-3 rounded-lg text-xs leading-relaxed">
              {prompt.expected_response}
            </div>
          </div>
        )}

        {/* Imagem Multimodal se existir */}
        {prompt.type === "MULTIMODAL" && prompt.image_base64 && (
          <div>
            <h4 className="text-xs font-semibold text-purple-600 dark:text-purple-400 uppercase tracking-wider mb-1.5 flex items-center gap-1">
              <ImageIcon className="h-3.5 w-3.5" /> Imagem Anexada ({prompt.image_format})
            </h4>
            <div className="bg-muted p-2 rounded-lg border border-border flex justify-center items-center max-h-64 overflow-hidden">
              <img
                src={`data:image/${prompt.image_format?.toLowerCase() || "png"};base64,${prompt.image_base64}`}
                alt="Prompt Multimodal"
                className="max-h-60 object-contain rounded"
              />
            </div>
          </div>
        )}
      </div>

      <DialogFooter>
        <Button variant="outline" onClick={() => onOpenChange(false)}>
          Fechar
        </Button>
      </DialogFooter>
    </Dialog>
  );
}
