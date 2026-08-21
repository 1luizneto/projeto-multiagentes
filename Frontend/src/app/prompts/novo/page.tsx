"use client";

import React, { useState, useRef } from "react";
import { useRouter } from "next/navigation";
import { toast } from "sonner";
import {
  ArrowLeft,
  Save,
  TerminalSquare,
  FileText,
  ImageIcon,
  Upload,
  Trash2,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";
import { motion } from "framer-motion";

import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Switch } from "@/components/ui/switch";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { promptService } from "@/lib/services/prompt-service";
import { CreatePromptDTO, PromptType, ImageFormat } from "@/types/prompt";
import { processImageFile, estimateTokenCount } from "@/lib/utils/image-converter";

export default function NewPromptPage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [formData, setFormData] = useState<CreatePromptDTO>({
    label: "",
    text: "",
    expected_response: "",
    type: "TEXT",
    is_active: true,
    can_be_skipped: false,
  });

  // Multimodal state
  const [imageBase64, setImageBase64] = useState<string | null>(null);
  const [imageFormat, setImageFormat] = useState<ImageFormat>("PNG");
  const [imageSizeFormatted, setImageSizeFormatted] = useState<string | null>(null);
  const [imageError, setImageError] = useState<string | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setImageError(null);
    const result = await processImageFile(file);

    if (!result.valid) {
      setImageError(result.error || "Arquivo de imagem inválido.");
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
    toast.success("Imagem anexada com sucesso!");
  };

  const handleRemoveImage = () => {
    setImageBase64(null);
    setImageSizeFormatted(null);
    setImageError(null);
    if (fileInputRef.current) fileInputRef.current.value = "";
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!formData.label.trim()) {
      toast.error("Informe um rótulo para o prompt.");
      return;
    }
    if (!formData.text.trim()) {
      toast.error("O texto da instrução não pode estar vazio.");
      return;
    }
    if (!formData.expected_response?.trim()) {
      toast.error("O gabarito esperado (ground-truth) é obrigatório.");
      return;
    }
    if (formData.text.length > 5000) {
      toast.error("O prompt excede o limite máximo de 5000 caracteres.");
      return;
    }
    if (formData.type === "MULTIMODAL" && !imageBase64) {
      toast.error("Prompts multimodais exigem o anexo de uma imagem.");
      return;
    }

    try {
      setIsSubmitting(true);
      await promptService.createPrompt({
        ...formData,
        label: formData.label.trim(),
        text: formData.text.trim(),
        expected_response: formData.expected_response.trim(),
        image_base64: formData.type === "MULTIMODAL" ? imageBase64 : undefined,
        image_format: formData.type === "MULTIMODAL" ? imageFormat : undefined,
      });
      toast.success("Prompt criado com sucesso.");
      router.push("/prompts");
    } catch (err: unknown) {
      toast.error(err instanceof Error ? err.message : "Erro ao criar prompt.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const estimatedTokens = estimateTokenCount(formData.text);

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      className="mx-auto max-w-3xl space-y-8 p-6 md:p-12"
    >
      <header className="flex items-center justify-between gap-4 border-b-2 border-border pb-6">
        <div className="flex items-center gap-4">
          <div>
            <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight">
              <TerminalSquare className="h-8 w-8 text-primary" />
              NEW PROMPT
            </h1>
            <p className="mt-1 font-mono text-xs uppercase tracking-wider text-muted-foreground">
              Cadastrar nova instrução no repositório
            </p>
          </div>
        </div>
        <Button
          variant="outline"
          size="icon"
          onClick={() => router.push("/prompts")}
          className="rounded-sm border-2 border-border shadow-sm hover:bg-secondary"
        >
          <ArrowLeft className="h-4 w-4" />
        </Button>
      </header>

      <form
        onSubmit={handleSubmit}
        className="space-y-6 rounded-sm border border-border bg-card p-6 shadow-sm font-mono"
      >
        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          <div className="space-y-2">
            <Label className="font-mono text-xs uppercase text-muted-foreground">
              Rótulo (Label) <span className="text-primary">*</span>
            </Label>
            <Input
              required
              maxLength={100}
              className="rounded-sm font-mono text-sm"
              placeholder="ex: math-reasoning-01"
              value={formData.label}
              onChange={(e) => setFormData({ ...formData, label: e.target.value })}
            />
          </div>
          <div className="space-y-2">
            <Label className="font-mono text-xs uppercase text-muted-foreground">Tipo de Prompt</Label>
            <Select
              value={formData.type}
              onValueChange={(val: PromptType) => setFormData({ ...formData, type: val })}
            >
              <SelectTrigger className="rounded-sm font-mono text-sm">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="TEXT">
                  <span className="flex items-center gap-2">
                    <FileText className="h-4 w-4" /> Textual (SLM Standard)
                  </span>
                </SelectItem>
                <SelectItem value="MULTIMODAL">
                  <span className="flex items-center gap-2">
                    <ImageIcon className="h-4 w-4" /> Multimodal (VLM - Visão)
                  </span>
                </SelectItem>
              </SelectContent>
            </Select>
          </div>
        </div>

        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <Label className="font-mono text-xs uppercase text-muted-foreground">
              Conteúdo / Pergunta <span className="text-primary">*</span>
            </Label>
            <div className="flex items-center gap-2 text-[10px] text-muted-foreground">
              <Badge variant="outline" className="font-mono text-[10px]">
                ~{estimatedTokens} tokens
              </Badge>
              <span>{formData.text.length}/5000 chars</span>
            </div>
          </div>
          <Textarea
            required
            maxLength={5000}
            className="min-h-[140px] rounded-sm font-mono text-xs leading-relaxed"
            placeholder="Digite a instrução a ser enviada ao modelo..."
            value={formData.text}
            onChange={(e) => setFormData({ ...formData, text: e.target.value })}
          />
        </div>

        <div className="space-y-2">
          <Label className="font-mono text-xs uppercase text-muted-foreground">
            Gabarito Esperado (Ground-Truth) <span className="text-primary">*</span>
          </Label>
          <Textarea
            required
            className="min-h-[80px] rounded-sm font-mono text-xs leading-relaxed"
            placeholder="Resposta ideal para avaliação de qualidade do LLM-as-Judge..."
            value={formData.expected_response || ""}
            onChange={(e) => setFormData({ ...formData, expected_response: e.target.value })}
          />
        </div>

        {/* Seção Multimodal */}
        {formData.type === "MULTIMODAL" && (
          <div className="space-y-4 rounded-sm border border-border bg-secondary/20 p-4">
            <div className="flex items-center justify-between">
              <Label className="flex items-center gap-2 font-mono text-xs uppercase text-foreground font-semibold">
                <ImageIcon className="h-4 w-4 text-primary" />
                Imagem para o Modelo Vision-Language
              </Label>
              <Badge variant="outline" className="font-mono text-[10px] uppercase">
                Máx 10MB · PNG/JPG/WEBP
              </Badge>
            </div>

            {imageError && (
              <Alert variant="destructive" className="py-2 font-mono">
                <AlertCircle className="h-4 w-4" />
                <AlertTitle className="text-xs">Erro na Imagem</AlertTitle>
                <AlertDescription className="text-xs">{imageError}</AlertDescription>
              </Alert>
            )}

            {imageBase64 ? (
              <div className="flex items-center gap-4 rounded-sm border border-border bg-card p-3">
                <div className="relative h-16 w-16 overflow-hidden rounded-sm border border-border bg-muted">
                  <img
                    src={`data:image/${imageFormat.toLowerCase()};base64,${imageBase64}`}
                    alt="Preview"
                    className="h-full w-full object-cover"
                  />
                </div>
                <div className="flex-1 min-w-0 font-mono">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                    <span className="text-xs font-semibold">Imagem Anexada</span>
                    <Badge variant="outline" className="text-[10px]">
                      {imageFormat}
                    </Badge>
                  </div>
                  {imageSizeFormatted && (
                    <p className="text-[11px] text-muted-foreground mt-0.5">{imageSizeFormatted}</p>
                  )}
                </div>
                <Button
                  type="button"
                  variant="ghost"
                  size="icon"
                  onClick={handleRemoveImage}
                  className="h-8 w-8 text-destructive hover:bg-destructive/10"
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
                  accept="image/png,image/jpeg,image/jpg,image/webp"
                  className="hidden"
                  id="image-file-input"
                />
                <label
                  htmlFor="image-file-input"
                  className="flex flex-col items-center justify-center w-full h-28 border-2 border-dashed border-border hover:border-primary rounded-sm cursor-pointer bg-card hover:bg-muted/40 transition-colors"
                >
                  <Upload className="h-6 w-6 text-muted-foreground mb-1" />
                  <span className="text-xs font-medium text-foreground font-mono">
                    Clique para selecionar uma imagem (PNG, JPG, WEBP)
                  </span>
                  <span className="text-[10px] text-muted-foreground mt-0.5 font-mono">
                    Tamanho máximo: 10MB
                  </span>
                </label>
              </div>
            )}

            <div className="flex items-center space-x-2 pt-1">
              <Switch
                id="can_be_skipped"
                checked={formData.can_be_skipped}
                onCheckedChange={(checked) => setFormData({ ...formData, can_be_skipped: checked })}
              />
              <Label htmlFor="can_be_skipped" className="font-mono text-xs uppercase cursor-pointer text-muted-foreground">
                Permitir pular se o modelo não tiver suporte a visão (can_be_skipped)
              </Label>
            </div>
          </div>
        )}

        <div className="flex justify-end gap-3 border-t border-border pt-6">
          <Button
            type="button"
            variant="ghost"
            onClick={() => router.push("/prompts")}
            className="rounded-sm font-mono uppercase text-xs"
          >
            Cancelar
          </Button>
          <Button
            type="submit"
            disabled={isSubmitting}
            className="gap-2 rounded-sm font-mono uppercase text-xs border-2 border-primary"
          >
            <Save className="h-4 w-4" /> {isSubmitting ? "Salvando..." : "Salvar Prompt"}
          </Button>
        </div>
      </form>
    </motion.div>
  );
}