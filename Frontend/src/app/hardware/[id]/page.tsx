"use client";

import React, { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import {
  ArrowLeft,
  Trash2,
  Save,
  Loader2,
  Cpu,
  MemoryStick,
  TerminalSquare,
  FileText,
  AlertTriangle
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";

import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
  AlertDialogCancel,
} from "@/components/ui/alert-dialog";
import { fetchAPI } from "@/lib/api";

export default function HardwareDetailPage() {
  const params = useParams();
  const router = useRouter();
  const id = params.id as string;

  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);

  const [name, setName] = useState("");
  const [vcpus, setVcpus] = useState("");
  const [ram, setRam] = useState("");
  const [ramUnit, setRamUnit] = useState<"GB" | "MB">("GB");

  useEffect(() => {
    loadProfile();
  }, [id]);

  const loadProfile = async () => {
    try {
      const data = await fetchAPI(`/hardware-profiles/${id}/`);
      setName(data.name);
      setVcpus(data.vcpus.toString());

      const match = data.ram_display.match(/^([\d.]+)\s*([a-zA-Z]+)$/);
      if (match) {
        setRam(match[1]);
        setRamUnit(match[2].toUpperCase() as "GB" | "MB");
      }
    } catch (error) {
      toast.error("ERR_FILE_NOT_FOUND");
      router.push("/hardware");
    } finally {
      setIsLoading(false);
    }
  };

  const handleUpdate = async () => {
    setIsSaving(true);
    try {
      await fetchAPI(`/hardware-profiles/${id}/`, {
        method: "PUT",
        body: JSON.stringify({
          name,
          vcpus: parseInt(vcpus),
          ram_value: parseFloat(ram),
          ram_unit: ramUnit,
        }),
      });
      toast.success("PROFILE_MODIFIED_SUCCESSFULLY");
    } catch (error: any) {
      toast.error("ERR_UPDATE_FAILED", { description: error.message });
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async () => {
    setIsDeleting(true);
    try {
      await fetchAPI(`/hardware-profiles/${id}/?confirm=true`, { method: "DELETE" });
      toast.success("PROFILE_DELETED");
      router.push("/hardware");
    } catch (error: any) {
      toast.error("ERR_DELETION_FAILED", { description: error.message });
      setIsDeleting(false);
      setShowDeleteModal(false);
    }
  };

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-4">
        <Loader2 className="h-8 w-8 animate-spin text-primary" />
        <p className="text-sm font-mono font-bold uppercase tracking-widest animate-pulse text-muted-foreground">
          &gt; Lendo setores do disco...
        </p>
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      className="p-6 md:p-12 max-w-3xl mx-auto space-y-6"
    >
      {/* Cabeçalho */}
      <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
            <TerminalSquare className="h-8 w-8 text-primary" />
            EDIT PROFILES
          </h1>
          <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono">
            /sys/env/edge_devices/modify/{id}
          </p>
        </div>

        <Link href="/hardware">
          <motion.div whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}>
            <Button variant="outline" className="gap-2 rounded-sm border-2 border-border shadow-sm font-bold uppercase tracking-wider text-xs hover:bg-secondary">
              <ArrowLeft className="h-4 w-4" /> Voltar
            </Button>
          </motion.div>
        </Link>
      </header>

      {/* Retro Toolbar (Menu Horizontal) */}
      <div className="flex items-center justify-between bg-muted/40 border border-border rounded-sm p-1 shadow-sm">
        <div className="flex gap-1">
          {/* Botão de Salvar (Diskete) */}
          <div className="relative group">
            <Button
              variant="ghost"
              size="icon"
              disabled={isSaving}
              onClick={handleUpdate}
              className="rounded-sm hover:bg-primary hover:text-primary-foreground h-9 w-9 transition-colors disabled:opacity-50"
            >
              {isSaving ? <Loader2 className="h-4 w-4 animate-spin" /> : <Save className="h-4 w-4" />}
            </Button>
            {/* Tooltip Customizada */}
            <div className="absolute top-full mt-2 left-0 bg-foreground text-background text-[10px] font-mono font-bold uppercase tracking-widest px-2 py-1 rounded-none opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity whitespace-nowrap z-50">
              Sobrescrever Arquivo
            </div>
          </div>

          {/* Botão de Benchmarks */}
          <div className="relative group">
            <Button
              variant="ghost"
              size="icon"
              className="rounded-sm hover:bg-primary hover:text-primary-foreground h-9 w-9 transition-colors"
            >
              <FileText className="h-4 w-4" />
            </Button>
            {/* Tooltip Customizada */}
            <div className="absolute top-full mt-2 left-0 bg-foreground text-background text-[10px] font-mono font-bold uppercase tracking-widest px-2 py-1 rounded-none opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity whitespace-nowrap z-50">
              Consultar Benchs
            </div>
          </div>
        </div>

        {/* Botão de Deletar com Modal */}
        <AlertDialog open={showDeleteModal} onOpenChange={setShowDeleteModal}>
          <AlertDialogTrigger asChild>
            <div className="relative group cursor-pointer">
              <motion.button
                whileHover={{ rotate: [-5, 5, -5, 5, 0], scale: 1.1 }}
                transition={{ duration: 0.3 }}
                className="flex items-center justify-center rounded-sm text-muted-foreground hover:bg-destructive hover:text-destructive-foreground h-9 w-9 transition-colors border border-transparent hover:border-destructive"
              >
                <Trash2 className="h-4 w-4" />
              </motion.button>
              <div className="absolute top-full mt-2 right-0 bg-destructive text-destructive-foreground text-[10px] font-mono font-bold uppercase tracking-widest px-2 py-1 rounded-none opacity-0 pointer-events-none group-hover:opacity-100 transition-opacity whitespace-nowrap z-50">
                Remover_Perfil.exe
              </div>
            </div>
          </AlertDialogTrigger>

          <AlertDialogContent className="bg-card border-2 border-destructive shadow-[4px_4px_0px_0px_rgb(239,68,68)] rounded-none p-0 overflow-hidden sm:max-w-[400px]">
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              transition={{ type: "spring", stiffness: 400, damping: 25 }}
            >
              <div className="bg-destructive text-destructive-foreground px-4 py-2 flex items-center justify-between border-b-2 border-destructive font-mono text-sm font-bold uppercase tracking-widest">
                <span className="flex items-center gap-2">
                  <AlertTriangle className="h-4 w-4" /> System_Warning
                </span>
              </div>
              <div className="p-6 space-y-4">
                <AlertDialogHeader>
                  <AlertDialogTitle className="font-bold text-foreground">
                    Exclusão Crítica!
                  </AlertDialogTitle>
                  <AlertDialogDescription className="font-mono text-xs text-muted-foreground">
                    Você está prestes a formatar este perfil do registro.
                    <br/><br/>
                    <span className="font-bold text-foreground">AVISO:</span> Os benchmarks antigos vinculados a ele <span className="underline">não</span> serão afetados pela operação.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter className="sm:justify-between border-t border-border/50 pt-4 mt-4">
                  <AlertDialogCancel className="rounded-none border-border font-mono text-xs uppercase tracking-wider hover:bg-secondary">
                    Abortar
                  </AlertDialogCancel>
                  <Button
                    variant="destructive"
                    onClick={handleDelete}
                    disabled={isDeleting}
                    className="rounded-none font-mono font-bold text-xs uppercase tracking-wider"
                  >
                    {isDeleting ? "Excluindo..." : "Confirmar_DEL"}
                  </Button>
                </AlertDialogFooter>
              </div>
            </motion.div>
          </AlertDialogContent>
        </AlertDialog>
      </div>

      {/* Janela de Configuração */}
      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.1 }}
        className="border border-border rounded-sm bg-card overflow-hidden shadow-sm relative"
      >
        {/* Barra superior da janela */}
        <div className="h-8 border-b border-border bg-muted/50 flex items-center justify-between px-4">
          <span className="text-[10px] font-mono font-bold uppercase tracking-widest text-muted-foreground">
            {name.toLowerCase().replace(/\s+/g, '-')}.cfg
          </span>
          <div className="flex gap-1.5">
            <div className="w-1.5 h-1.5 rounded-full bg-border" />
            <div className="w-1.5 h-1.5 rounded-full bg-border" />
            <div className="w-1.5 h-1.5 rounded-full bg-border" />
          </div>
        </div>

        {/* Grid de Fundo */}
        <div className="absolute inset-0 opacity-[0.02] pointer-events-none mt-8" style={{ backgroundImage: "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)", backgroundSize: "16px 16px" }} />

        <div className="p-6 md:p-8 space-y-8 relative z-10">

          {/* Input Nome */}
          <div className="space-y-3">
            <Label className="font-bold text-xs uppercase tracking-wider text-muted-foreground flex items-center gap-2">
              <TerminalSquare className="h-4 w-4 text-primary" /> Profile Name
            </Label>
            <Input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="rounded-sm border-border bg-background/50 font-mono focus-visible:ring-primary/50 focus-visible:border-primary transition-colors h-11"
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
                className="rounded-sm border-border bg-background/50 font-mono focus-visible:ring-primary/50 focus-visible:border-primary transition-colors h-11"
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
                  className="flex-1 rounded-sm border-border bg-background/50 font-mono focus-visible:ring-primary/50 focus-visible:border-primary transition-colors h-11"
                />
                <Select value={ramUnit} onValueChange={(v: "GB" | "MB") => setRamUnit(v)}>
                  <SelectTrigger className="w-[100px] rounded-sm border-border bg-background/50 font-mono font-bold focus:ring-primary/50 focus:border-primary h-11">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent className="rounded-sm border-border font-mono">
                    <SelectItem value="GB">GB</SelectItem>
                    <SelectItem value="MB">MB</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
}
