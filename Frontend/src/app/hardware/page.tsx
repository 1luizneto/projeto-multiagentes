"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { LayoutGrid, List as ListIcon, Plus, Cpu, TerminalSquare } from "lucide-react";
import { IsoModel } from "@/components/iso-model";
import { motion, AnimatePresence, type Variants } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { fetchAPI } from "@/lib/api";

interface HardwareProfile {
  id: number;
  name: string;
  vcpus: number;
  ram_display: string;
  createdAt?: string;
}

const containerVariants: Variants = {
  hidden: { opacity: 0 },
  show: {
    opacity: 1,
    transition: { staggerChildren: 0.1 }
  }
};

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 20 },
  show: {
    opacity: 1,
    y: 0,
    transition: { type: "spring", stiffness: 260, damping: 20 }
  }
};

// Função auxiliar para formatar o nome do perfil como arquivo .cfg
const formatFileName = (name: string) => {
  return `${name.toLowerCase().replace(/\s+/g, '-')}.cfg`;
};

// Função auxiliar para formatar a RAM por extenso
const formatRamDisplay = (ram: string) => {
  if (!ram) return "";
  return ram.replace(/GB/i, " Gigabytes").replace(/MB/i, " Megabytes").trim();
};

export default function HardwareListPage() {
  const [profiles, setProfiles] = useState<HardwareProfile[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");

  useEffect(() => {
    loadProfiles();
  }, []);

  const loadProfiles = async () => {
    try {
      const data = await fetchAPI("/hardware-profiles/");
      setProfiles(data);
    } catch (error: any) {
      toast.error("Erro ao carregar", { description: error.message });
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      className="p-6 md:p-12 max-w-7xl mx-auto space-y-8"
    >
      {/* Cabeçalho */}
      <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 border-b-2 border-border pb-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
            <TerminalSquare className="h-8 w-8 text-primary" />
            HARDWARE PROFILES
          </h1>
            <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono">
            Perfis simulados de dispositivos edge
          </p>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center bg-secondary border border-border p-1 rounded-sm shadow-sm">
            <Button
              variant={viewMode === "list" ? "default" : "ghost"}
              size="icon"
              className="h-8 w-8 rounded-sm transition-colors"
              onClick={() => setViewMode("list")}
            >
              <ListIcon className="h-4 w-4" />
            </Button>
            <Button
              variant={viewMode === "grid" ? "default" : "ghost"}
              size="icon"
              className="h-8 w-8 rounded-sm transition-colors"
              onClick={() => setViewMode("grid")}
            >
              <LayoutGrid className="h-4 w-4" />
            </Button>
          </div>

          <Link href="/hardware/novo">
            <motion.div whileHover={{ scale: 1.05 }} whileTap={{ scale: 0.95 }}>
              <Button className="gap-2 rounded-sm border-2 border-primary shadow-sm font-bold uppercase tracking-wider text-xs">
                <Plus className="h-4 w-4" /> Add Profile
              </Button>
            </motion.div>
          </Link>
        </div>
      </header>

      {/* Conteúdo */}
      {isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-x-6 gap-y-10">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="flex flex-col gap-3">
              <Skeleton className="aspect-video w-full rounded-sm bg-muted/60" />
              <div className="flex gap-3 px-1">
                <Skeleton className="w-9 h-9 rounded-full bg-muted/60 shrink-0" />
                <div className="space-y-2 flex-1">
                  <Skeleton className="h-4 w-[80%] bg-muted/60" />
                  <Skeleton className="h-3 w-[50%] bg-muted/60" />
                </div>
              </div>
            </div>
          ))}
        </div>
      ) : profiles.length === 0 ? (
        <div className="text-center py-20 border-2 border-dashed border-border bg-secondary/10 rounded-sm">
          <p className="text-muted-foreground font-mono">&gt; 0 devices_found.log</p>
        </div>
      ) : viewMode === "grid" ? (

        /* VISUALIZAÇÃO GRID */
        <motion.div
          variants={containerVariants}
          initial="hidden"
          animate="show"
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-x-6 gap-y-10"
        >
          {profiles.map((profile) => (
            <Link key={profile.id} href={`/hardware/${profile.id}`}>
              <motion.div
                variants={itemVariants}
                // Removido o 'initial' conflitante para respeitar a animação em cascata (stagger) do container
                whileHover="hover"
                className="relative group cursor-pointer block h-full"
              >
                {/* AURA BACKGROUND: Passado para Tailwind. Z-0 para ficar atrás, e scale para o efeito crescer */}
                <div className="absolute inset-[-16px] bg-secondary/60 border border-border/50 rounded-lg opacity-0 scale-95 transition-all duration-300 ease-out group-hover:opacity-100 group-hover:scale-100 z-0" />

                {/* ENVOLVRO O CONTEÚDO EM relative z-10 PARA FICAR ACIMA DA AURA */}
                <div className="flex flex-col gap-4 relative z-10">

                  {/* Thumbnail estilo Janela/Painel */}
                  <motion.div
                    whileHover={{ scale: 1.03 }}
                    transition={{ type: "spring", stiffness: 400, damping: 25 }}
                    className="relative aspect-video bg-card border border-border rounded-sm shadow-sm flex flex-col transition-colors group-hover:border-primary/50 overflow-hidden"
                  >
                    {/* Barra superior fina */}
                    <div className="h-6 border-b border-border bg-muted/50 flex items-center justify-between px-3">
                      <span className="text-[10px] font-mono font-bold uppercase tracking-widest text-muted-foreground">
                        {formatFileName(profile.name)}
                      </span>
                      <div className="flex gap-1.5">
                        <div className="w-1.5 h-1.5 rounded-full bg-border" />
                        <div className="w-1.5 h-1.5 rounded-full bg-border" />
                      </div>
                    </div>

                    {/* Corpo da Janela */}
                    <div className="flex-1 relative bg-background">
                      {/* Grid sutil no fundo */}
                      <div className="absolute inset-0 opacity-[0.03]" style={{ backgroundImage: "linear-gradient(var(--foreground) 1px, transparent 1px), linear-gradient(90deg, var(--foreground) 1px, transparent 1px)", backgroundSize: "16px 16px" }} />

                      {/* Estado Normal */}
                      <div className="absolute inset-0 flex items-center justify-center transition-opacity duration-300 opacity-100 group-hover:opacity-0">
                        <IsoModel variant="chip" size="md" />
                      </div>

                      {/* Estado Hover */}
                      <div className="absolute inset-0 p-5 flex flex-col justify-center transition-opacity duration-300 opacity-0 group-hover:opacity-100 z-10">
                        <div className="space-y-4 font-mono">
                          <div className="flex flex-col">
                            <span className="text-muted-foreground text-[10px] tracking-wider uppercase mb-0.5">CPU</span>
                            <span className="font-bold text-foreground text-sm">{profile.vcpus} cores</span>
                          </div>
                          <div className="flex flex-col">
                            <span className="text-muted-foreground text-[10px] tracking-wider uppercase mb-0.5">RAM</span>
                            <span className="font-bold text-foreground text-sm">{formatRamDisplay(profile.ram_display)}</span>
                          </div>
                        </div>

                        <div className="absolute bottom-3 left-5 font-mono font-bold text-xs text-foreground">
                          #{profile.id.toString().padStart(4, '0')}
                        </div>
                        <div className="absolute bottom-3 right-5 font-mono text-[11px] text-muted-foreground font-medium">
                          {profile.createdAt || "30.07.2026"}
                        </div>
                      </div>
                    </div>
                  </motion.div>

                  {/* Informações inferiores */}
                  <div className="flex gap-3 px-1">
                    <div className="w-9 h-9 rounded-full bg-secondary border border-border flex items-center justify-center flex-shrink-0 group-hover:bg-primary group-hover:text-primary-foreground group-hover:border-primary transition-colors">
                      <Cpu className="w-4 h-4" />
                    </div>
                    <div className="flex flex-col justify-center">
                      <h3 className="text-sm font-bold leading-tight text-foreground group-hover:text-primary transition-colors">
                        {profile.name}
                      </h3>
                      <p className="text-xs text-muted-foreground mt-1 font-medium flex items-center gap-1.5">
                        <span className="font-mono uppercase text-[10px] tracking-wider">Edge Node</span>
                        <span className="w-1 h-1 rounded-full bg-border" />
                        <span className="font-mono">{profile.vcpus}C / {profile.ram_display}</span>
                      </p>
                    </div>
                  </div>

                </div>
              </motion.div>
            </Link>
          ))}
        </motion.div>

      ) : (
        /* VISUALIZAÇÃO LISTA */
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          className="border border-border rounded-sm bg-card overflow-hidden shadow-sm"
        >
          <div className="h-8 border-b border-border bg-muted/50 flex items-center px-4 gap-2">
            <span className="text-[10px] font-bold text-muted-foreground tracking-widest uppercase font-mono">registry_table.db</span>
          </div>
          <Table>
            <TableHeader>
              <TableRow className="border-b border-border hover:bg-transparent">
                <TableHead className="font-bold text-xs uppercase tracking-wider text-muted-foreground">Profile Name</TableHead>
                <TableHead className="font-bold text-xs uppercase tracking-wider text-muted-foreground">Compute</TableHead>
                <TableHead className="font-bold text-xs uppercase tracking-wider text-muted-foreground">Memory</TableHead>
                <TableHead className="text-right font-bold text-xs uppercase tracking-wider text-muted-foreground">Action</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              <AnimatePresence>
                {profiles.map((profile) => (
                  <motion.tr
                    key={profile.id}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    className="border-b border-border/50 transition-colors hover:bg-secondary/40"
                  >
                    <TableCell className="font-bold text-sm">{profile.name}</TableCell>
                    <TableCell className="font-mono text-sm">{profile.vcpus} vCPUs</TableCell>
                    <TableCell className="font-mono text-sm">{profile.ram_display}</TableCell>
                    <TableCell className="text-right">
                      <Link href={`/hardware/${profile.id}`}>
                        <Button variant="outline" size="sm" className="rounded-sm border font-mono text-xs uppercase tracking-wider shadow-none hover:bg-primary hover:text-primary-foreground hover:border-primary">
                          Config
                        </Button>
                      </Link>
                    </TableCell>
                  </motion.tr>
                ))}
              </AnimatePresence>
            </TableBody>
          </Table>
        </motion.div>
      )}
    </motion.div>
  );
}
