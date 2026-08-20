"use client";

import React, { useState, useEffect, useRef } from "react";
import { Image as ImageIcon, Upload, AlertCircle, FileText, CheckCircle2, Trash2 } from "lucide-react";
import { toast } from "sonner";

import {
  Dialog,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";

import { PromptItem, CreatePromptDTO, PromptType, ImageFormat } from "@/types/prompt";
import { processImageFile, estimateTokenCount } from "@/lib/utils/image-converter";

interface PromptFormDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  promptToEdit?: PromptItem | null;
  onSubmit: (dto: CreatePromptDTO) => Promise<void>;
}

export function PromptFormDialog({
  open,
  onOpenChange,
  promptToEdit,
  onSubmit,
}: PromptFormDialogProps) {
  const [type, setType] = useState<PromptType>("TEXT");
  const [label, setLabel] = useState("");
  const [text, setText] = useState("");
  const [expectedResponse, setExpectedResponse] = useState("");
  const [isActive, setIsActive] = useState(true);

  // Estados de Imagem Multimodal
  const [imageBase64, setImageBase64] = useState<string | null>(null);
  const [imageFormat, setImageFormat] = useState<ImageFormat>("PNG");
  const [imageSizeFormatted, setImageSizeFormatted] = useState<string | null>(null);
  const [canBeSkipped, setCanBeSkipped] = useState(false);
  const [imageError, setImageError] = useState<string | null>(null);

  const [isSubmitting, setIsSubmitting] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (promptToEdit) {
      setType(promptToEdit.type || "TEXT");
      setLabel(promptToEdit.label || "");
      setText(promptToEdit.text || "");
      setExpectedResponse(promptToEdit.expected_response || "");
      setIsActive(promptToEdit.is_active ?? true);
      setImageBase64(promptToEdit.image_base64 || null);
      setImageFormat(promptToEdit.image_format || "PNG");
      setCanBeSkipped(promptToEdit.can_be_skipped ?? false);
      setImageSizeFormatted(null);
      setImageError(null);
    } else {
      // Form limpo para criação
      setType("TEXT");
      setLabel("");
      setText("");
      setExpectedResponse("");
      setIsActive(true);
      setImageBase64(null);
      setImageFormat("PNG");
      setCanBeSkipped(false);
      setImageSizeFormatted(null);
      setImageError(null);
    }
  }, [promptToEdit, open]);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setImageError(null);
    const result = await processImageFile(file);

    if (!result.valid) {
      setImageError(result.error || "Erro ao processar imagem.");
      setImageBase64(null);
      toast.error(result.error || "Arquivo de imagem inválido.");
      return;
    }

    setImageBase64(result.base64 || null);
    if (result.format) setImageFormat(result.format);
    if (result.sizeBytes) {
      const mb = (result.sizeBytes / (1024 * 1024)).toFixed(2);
      setImageSizeFormatted(`${mb} MB (${result.width}x${result.height}px)`);
    }
    toast.success("Imagem validada e anexada com sucesso!");
  };

  const handleRemoveImage = () => {
    setImageBase64(null);
    setImageSizeFormatted(null);
    setImageError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!label.trim()) {
      toast.error("Por favor, informe um rótulo (label) para o prompt.");
      return;
    }

    if (!text.trim()) {
      toast.error("O conteúdo do texto do prompt não pode estar vazio.");
      return;
    }

    if (text.length > 5000) {
      toast.error("O texto do prompt excede o limite máximo de 5000 caracteres.");
      return;
    }

    if (type === "MULTIMODAL" && !imageBase64) {
      toast.error("Prompts do tipo Multimodal exigem a inclusão de uma imagem em Base64.");
      return;
    }

    try {
      setIsSubmitting(true);
      await onSubmit({
        label: label.trim(),
        text: text.trim(),
        expected_response: expectedResponse.trim() || undefined,
        is_active: isActive,
        type,
        image_base64: type === "MULTIMODAL" ? imageBase64 : undefined,
        image_format: type === "MULTIMODAL" ? imageFormat : undefined,
        can_be_skipped: type === "MULTIMODAL" ? canBeSkipped : undefined,
      });
      onOpenChange(false);
    } catch (err: any) {
      toast.error(err?.message || "Erro ao salvar prompt.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const currentTokens = estimateTokenCount(text);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogHeader>
        <DialogTitle className="flex items-center gap-2">
          {promptToEdit ? (
            <>
              <FileText className="h-5 w-5 text-primary" /> Editar Prompt
            </>
          ) : (
            <>
              <FileText className="h-5 w-5 text-primary" /> Novo Prompt de Benchmark
            </>
          )}
        </DialogTitle>
        <DialogDescription>
          Preencha as configurações do prompt de teste. As regras de validação (max 5000 chars e 10MB por mídia) são alinhadas ao backend.
        </DialogDescription>
      </DialogHeader>

      <form onSubmit={handleSubmit} className="space-y-4 py-2">
        {/* Tipo de Prompt */}
        <div className="grid grid-cols-2 gap-4">
          <div>
            <Label htmlFor="prompt-type" className="text-sm font-semibold">
              Tipo de Prompt
            </Label>
            <Select
              value={type}
              onValueChange={(val: PromptType) => setType(val)}
              disabled={!!promptToEdit}
            >
              <SelectTrigger id="prompt-type" className="mt-1">
                <SelectValue placeholder="Selecione o tipo" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="TEXT">📝 Textual (SLM Standard)</SelectItem>
                <SelectItem value="MULTIMODAL">🖼️ Multimodal (VLM - Visão)</SelectItem>
              </SelectContent>
            </Select>
          </div>

          {/* Status Ativo */}
          <div>
            <Label htmlFor="prompt-active" className="text-sm font-semibold">
              Status no Benchmark
            </Label>
            <div className="flex items-center mt-2.5 space-x-2">
              <input
                type="checkbox"
                id="prompt-active"
                checked={isActive}
                onChange={(e) => setIsActive(e.target.checked)}
                className="h-4 w-4 rounded border-gray-300 text-primary focus:ring-primary cursor-pointer"
              />
              <label htmlFor="prompt-active" className="text-sm cursor-pointer select-none">
                Prompt Ativo para Execução
              </label>
            </div>
          </div>
        </div>

        {/* Rótulo / Label */}
        <div>
          <Label htmlFor="label" className="text-sm font-semibold">
            Rótulo (Label) <span className="text-red-500">*</span>
          </Label>
          <Input
            id="label"
            placeholder="Ex: Raciocínio Lógico Math - P01"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            maxLength={100}
            className="mt-1"
            required
          />
          <span className="text-xs text-muted-foreground mt-0.5 block">
            Nome identificador único do prompt no benchmark ({label.length}/100)
          </span>
        </div>

        {/* Texto do Prompt */}
        <div>
          <div className="flex justify-between items-center mb-1">
            <Label htmlFor="text" className="text-sm font-semibold">
              Texto do Prompt <span className="text-red-500">*</span>
            </Label>
            <div className="flex items-center gap-2 text-xs">
              <Badge variant="outline" className="font-normal">
                ~{currentTokens} tokens est.
              </Badge>
              <span
                className={`font-medium ${
                  text.length > 4500 ? "text-amber-500" : "text-muted-foreground"
                }`}
              >
                {text.length} / 5000 chars
              </span>
            </div>
          </div>
          <Textarea
            id="text"
            placeholder="Digite o texto de instrução ou prompt completo a ser enviado ao modelo..."
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={5000}
            rows={5}
            className="font-mono text-xs leading-relaxed"
            required
          />
        </div>

        {/* Resposta Esperada (Ground-Truth Opcional) */}
        <div>
          <Label htmlFor="expected" className="text-sm font-semibold">
            Resposta Esperada / Ground-Truth <span className="text-muted-foreground font-normal">(Opcional)</span>
          </Label>
          <Textarea
            id="expected"
            placeholder="Saída esperada para comparação e cálculo de acurácia/qualidade..."
            value={expectedResponse}
            onChange={(e) => setExpectedResponse(e.target.value)}
            rows={2}
            className="mt-1 text-xs"
          />
        </div>

        {/* Seção Multimodal (Upload de Imagem) */}
        {type === "MULTIMODAL" && (
          <div className="border border-border rounded-lg p-4 bg-muted/30 space-y-3 animate-in fade-in">
            <div className="flex items-center justify-between">
              <Label className="text-sm font-semibold flex items-center gap-1.5">
                <ImageIcon className="h-4 w-4 text-purple-500" />
                Imagem para o Modelo Multimodal (VLM)
              </Label>
              <Badge variant="purple">Máx 10MB | 4096px</Badge>
            </div>

            {imageError && (
              <Alert variant="destructive" className="py-2">
                <AlertCircle className="h-4 w-4" />
                <AlertTitle className="text-xs">Erro na Imagem</AlertTitle>
                <AlertDescription className="text-xs">{imageError}</AlertDescription>
              </Alert>
            )}

            {imageBase64 ? (
              <div className="flex items-center gap-4 bg-background p-3 rounded-md border border-border">
                <div className="relative h-16 w-16 bg-muted rounded overflow-hidden border border-border flex items-center justify-center">
                  {/* Preview da Imagem */}
                  <img
                    src={`data:image/${imageFormat.toLowerCase()};base64,${imageBase64}`}
                    alt="Preview"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                    <span className="text-sm font-medium">Imagem Anexada</span>
                    <Badge variant="outline">{imageFormat}</Badge>
                  </div>
                  {imageSizeFormatted && (
                    <p className="text-xs text-muted-foreground mt-0.5">{imageSizeFormatted}</p>
                  )}
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={handleRemoveImage}
                  className="text-red-500 hover:text-red-600 hover:bg-red-50"
                >
                  <Trash2 className="h-4 w-4" />
                </Button>
              </div>
            ) : (
              <div>
                <input
                  type="file"
                  ref={fileInputRef}
                  onChange={handleFileChange}
                  accept="image/png,image/jpeg,image/jpg,image/gif,image/webp"
                  className="hidden"
                  id="image-file-input"
                />
                <label
                  htmlFor="image-file-input"
                  className="flex flex-col items-center justify-center w-full h-28 border-2 border-dashed border-border hover:border-primary rounded-lg cursor-pointer bg-background hover:bg-muted/50 transition-colors"
                >
                  <Upload className="h-6 w-6 text-muted-foreground mb-1" />
                  <span className="text-xs font-medium text-foreground">
                    Clique para selecionar uma imagem (PNG, JPG, WEBP)
                  </span>
                  <span className="text-[11px] text-muted-foreground mt-0.5">
                    Tamanho máximo estrito: 10MB
                  </span>
                </label>
              </div>
            )}

            {/* Checkbox para can_be_skipped */}
            <div className="flex items-center space-x-2 pt-1">
              <input
                type="checkbox"
                id="can-be-skipped"
                checked={canBeSkipped}
                onChange={(e) => setCanBeSkipped(e.target.checked)}
                className="h-4 w-4 rounded border-gray-300 text-primary"
              />
              <label htmlFor="can-be-skipped" className="text-xs text-muted-foreground cursor-pointer">
                Permitir ignorar se o modelo não tiver suporte a visão (can_be_skipped)
              </label>
            </div>
          </div>
        )}

        <DialogFooter className="pt-2">
          <Button
            type="button"
            variant="outline"
            onClick={() => onOpenChange(false)}
            disabled={isSubmitting}
          >
            Cancelar
          </Button>
          <Button type="submit" disabled={isSubmitting}>
            {isSubmitting
              ? "Salvando..."
              : promptToEdit
              ? "Atualizar Prompt"
              : "Criar Prompt"}
          </Button>
        </DialogFooter>
      </form>
    </Dialog>
  );
}
