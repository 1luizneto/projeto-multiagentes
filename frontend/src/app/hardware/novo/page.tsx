"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import { ArrowLeft, Save, TerminalSquare, Cpu, AlertCircle } from "lucide-react";
import { motion } from "framer-motion";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { fetchAPI, APIError } from "@/lib/api";

type FieldErrors = Partial<Record<"name" | "vcpus" | "ram_value", string[]>>;

export default function NewHardwareProfilePage() {
  const router = useRouter();

  const [name, setName] = useState("");
  const [vcpus, setVcpus] = useState("");
  const [ramValue, setRamValue] = useState("");
  const [ramUnit, setRamUnit] = useState<"MB" | "GB">("GB");

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [generalError, setGeneralError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setFieldErrors({});
    setGeneralError(null);

    const vcpusNum = Number(vcpus);
    const ramNum = Number(ramValue);

    if (!name.trim()) {
      setFieldErrors({ name: ["Informe um nome para o perfil."] });
      return;
    }
    if (!Number.isInteger(vcpusNum) || vcpusNum < 1) {
      setFieldErrors({ vcpus: ["vCPUs deve ser um inteiro positivo (mínimo 1)."] });
      return;
    }
    if (!Number.isInteger(ramNum) || ramNum < 1) {
      setFieldErrors({ ram_value: ["RAM deve ser um valor positivo (mínimo 1)."] });
      return;
    }

    setIsSubmitting(true);
    try {
      await fetchAPI("/hardware-profiles/", {
        method: "POST",
        body: JSON.stringify({
          name: name.trim(),
          vcpus: vcpusNum,
          ram_value: ramNum,
          ram_unit: ramUnit,
        }),
      });
      toast.success("Perfil criado", {
        description: `${name.trim()} foi adicionado aos perfis de hardware.`,
      });
      router.push("/hardware");
      router.refresh();
    } catch (err) {
      if (err instanceof APIError && err.data && typeof err.data === "object") {
        const next: FieldErrors = {};
        for (const key of ["name", "vcpus", "ram_value"] as const) {
          const msg = err.data[key];
          if (Array.isArray(msg) && msg.length > 0) next[key] = msg.map(String);
        }
        setFieldErrors(next);
        if (Object.keys(next).length === 0) {
          setGeneralError(err.message);
        }
      } else if (err instanceof Error) {
        setGeneralError(err.message);
      } else {
        setGeneralError("Erro desconhecido ao criar o perfil.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 15 }}
      animate={{ opacity: 1, y: 0 }}
      className="p-6 md:p-12 max-w-3xl mx-auto space-y-8"
    >
      <header className="flex flex-col gap-4 border-b-2 border-border pb-6">
        <Link
          href="/hardware"
          className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-muted-foreground hover:text-primary transition-colors w-fit"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Voltar para profiles
        </Link>
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
            <TerminalSquare className="h-8 w-8 text-primary" />
            NEW HARDWARE PROFILE
          </h1>
          <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono">
            /sys/env/edge_devices/create
          </p>
        </div>
      </header>

      <form
        onSubmit={handleSubmit}
        className="space-y-6 border border-border bg-card rounded-sm p-6 shadow-sm"
      >
        <div className="space-y-2">
          <Label htmlFor="name" className="font-mono uppercase text-xs tracking-wider">
            Profile Name
          </Label>
          <Input
            id="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="ex: jetson-nano"
            className="font-mono"
            aria-invalid={!!fieldErrors.name}
          />
          {fieldErrors.name?.map((m, i) => (
            <p key={i} className="text-xs text-destructive flex items-center gap-1.5">
              <AlertCircle className="h-3 w-3" />
              {m}
            </p>
          ))}
          <p className="text-[11px] text-muted-foreground font-mono">
            Letras minúsculas, números e hífens. Deve começar e terminar com letra ou número.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
          <div className="space-y-2">
            <Label htmlFor="vcpus" className="font-mono uppercase text-xs tracking-wider">
              vCPUs
            </Label>
            <Input
              id="vcpus"
              type="number"
              min={1}
              value={vcpus}
              onChange={(e) => setVcpus(e.target.value)}
              placeholder="4"
              className="font-mono"
              aria-invalid={!!fieldErrors.vcpus}
            />
            {fieldErrors.vcpus?.map((m, i) => (
              <p key={i} className="text-xs text-destructive flex items-center gap-1.5">
                <AlertCircle className="h-3 w-3" />
                {m}
              </p>
            ))}
          </div>

          <div className="space-y-2">
            <Label className="font-mono uppercase text-xs tracking-wider">RAM</Label>
            <div className="flex gap-2">
              <Input
                type="number"
                min={1}
                value={ramValue}
                onChange={(e) => setRamValue(e.target.value)}
                placeholder="8"
                className="font-mono"
                aria-invalid={!!fieldErrors.ram_value}
              />
              <Select value={ramUnit} onValueChange={(v) => setRamUnit(v as "MB" | "GB")}>
                <SelectTrigger className="w-24 font-mono">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="MB">MB</SelectItem>
                  <SelectItem value="GB">GB</SelectItem>
                </SelectContent>
              </Select>
            </div>
            {fieldErrors.ram_value?.map((m, i) => (
              <p key={i} className="text-xs text-destructive flex items-center gap-1.5">
                <AlertCircle className="h-3 w-3" />
                {m}
              </p>
            ))}
          </div>
        </div>

        {generalError && (
          <div className="rounded-sm border border-destructive/40 bg-destructive/10 p-3 text-xs text-destructive flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {generalError}
          </div>
        )}

        <div className="flex items-center justify-end gap-3 pt-2 border-t border-border">
          <Button
            type="button"
            variant="ghost"
            onClick={() => router.push("/hardware")}
            disabled={isSubmitting}
            className="font-mono uppercase text-xs tracking-wider"
          >
            Cancelar
          </Button>
          <Button
            type="submit"
            disabled={isSubmitting}
            className="gap-2 font-bold uppercase tracking-wider text-xs border-2 border-primary"
          >
            <Save className="h-4 w-4" />
            {isSubmitting ? "Salvando..." : "Criar Perfil"}
          </Button>
        </div>
      </form>

      <div className="flex items-start gap-3 rounded-sm border border-border bg-secondary/30 p-4 text-xs text-muted-foreground">
        <Cpu className="h-4 w-4 mt-0.5 shrink-0 text-primary" />
        <p className="font-mono leading-relaxed">
          Os valores informados serão validados contra a capacidade real do host antes de
          persistir (US-04). Caso excedam vCPUs ou RAM disponíveis, a criação será rejeitada.
        </p>
      </div>
    </motion.div>
  );
}