"use client";

import React, { useEffect, useState } from "react";
import { useRouter, useParams } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import {
  ArrowLeft,
  Save,
  Trash2,
  TerminalSquare,
  Cpu,
  AlertCircle,
  Pencil,
  X,
} from "lucide-react";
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

interface HardwareProfile {
  id: number;
  name: string;
  vcpus: number;
  ram_display: string;
  created_at?: string;
}

type FieldErrors = Partial<Record<"name" | "vcpus" | "ram_value", string[]>>;

export default function HardwareProfileDetailPage() {
  const router = useRouter();
  const params = useParams<{ id: string }>();
  const profileId = params?.id;

  const [profile, setProfile] = useState<HardwareProfile | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [isEditing, setIsEditing] = useState(false);
  const [name, setName] = useState("");
  const [vcpus, setVcpus] = useState("");
  const [ramValue, setRamValue] = useState("");
  const [ramUnit, setRamUnit] = useState<"MB" | "GB">("GB");
  const [isSaving, setIsSaving] = useState(false);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [generalError, setGeneralError] = useState<string | null>(null);

  const [confirmDelete, setConfirmDelete] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    if (!profileId) return;
    loadProfile();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [profileId]);

  const loadProfile = async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const data: HardwareProfile = await fetchAPI(`/hardware-profiles/${profileId}/`);
      setProfile(data);
      setName(data.name);
      setVcpus(String(data.vcpus));
      const match = data.ram_display?.match(/^(\d+)\s*(GB|MB)$/);
      if (match) {
        setRamValue(match[1]);
        setRamUnit(match[2] as "MB" | "GB");
      }
    } catch (err) {
      if (err instanceof Error) setLoadError(err.message);
      else setLoadError("Erro ao carregar perfil.");
    } finally {
      setIsLoading(false);
    }
  };

  const startEdit = () => {
    setFieldErrors({});
    setGeneralError(null);
    setIsEditing(true);
  };

  const cancelEdit = () => {
    if (!profile) return;
    setName(profile.name);
    setVcpus(String(profile.vcpus));
    const match = profile.ram_display?.match(/^(\d+)\s*(GB|MB)$/);
    if (match) {
      setRamValue(match[1]);
      setRamUnit(match[2] as "MB" | "GB");
    }
    setFieldErrors({});
    setGeneralError(null);
    setIsEditing(false);
  };

  const handleSave = async (e: React.FormEvent) => {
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

    setIsSaving(true);
    try {
      const updated: HardwareProfile = await fetchAPI(`/hardware-profiles/${profileId}/`, {
        method: "PATCH",
        body: JSON.stringify({
          name: name.trim(),
          vcpus: vcpusNum,
          ram_value: ramNum,
          ram_unit: ramUnit,
        }),
      });
      setProfile(updated);
      setIsEditing(false);
      toast.success("Perfil atualizado", {
        description: `${updated.name} foi salvo com sucesso.`,
      });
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
        setGeneralError("Erro desconhecido ao atualizar o perfil.");
      }
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async () => {
    setIsDeleting(true);
    try {
      await fetchAPI(`/hardware-profiles/${profileId}/?confirm=true`, {
        method: "DELETE",
      });
      toast.success("Perfil excluído", {
        description: `${profile?.name} foi removido.`,
      });
      router.push("/hardware");
      router.refresh();
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Erro ao excluir perfil.";
      toast.error("Falha ao excluir", { description: msg });
      setConfirmDelete(false);
    } finally {
      setIsDeleting(false);
    }
  };

  if (isLoading) {
    return (
      <div className="p-6 md:p-12 max-w-3xl mx-auto space-y-6">
        <div className="h-8 w-48 bg-muted rounded animate-pulse" />
        <div className="h-64 bg-muted rounded animate-pulse" />
      </div>
    );
  }

  if (loadError || !profile) {
    return (
      <div className="p-6 md:p-12 max-w-3xl mx-auto space-y-4">
        <Link
          href="/hardware"
          className="inline-flex items-center gap-2 text-xs font-mono uppercase tracking-wider text-muted-foreground hover:text-primary transition-colors w-fit"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Voltar para profiles
        </Link>
        <div className="rounded-sm border border-destructive/40 bg-destructive/10 p-4 text-sm text-destructive flex items-center gap-2">
          <AlertCircle className="h-4 w-4 shrink-0" />
          {loadError ?? "Perfil não encontrado."}
        </div>
      </div>
    );
  }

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
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-3xl font-bold tracking-tight flex items-center gap-3">
              <TerminalSquare className="h-8 w-8 text-primary" />
              {profile.name}
            </h1>
            <p className="text-muted-foreground mt-1 text-sm font-medium uppercase tracking-wider font-mono">
              /sys/env/edge_devices/{profile.name}.cfg · #{profile.id.toString().padStart(4, "0")}
            </p>
          </div>
          {!isEditing && (
            <Button
              onClick={startEdit}
              variant="outline"
              className="gap-2 font-mono uppercase text-xs tracking-wider"
            >
              <Pencil className="h-4 w-4" />
              Editar
            </Button>
          )}
        </div>
      </header>

      {!isEditing ? (
        <div className="space-y-6">
          <div className="border border-border bg-card rounded-sm shadow-sm divide-y divide-border">
            <Row label="Profile Name" value={profile.name} />
            <Row label="vCPUs" value={`${profile.vcpus} cores`} />
            <Row label="Memory" value={profile.ram_display} />
            <Row
              label="Created At"
              value={
                profile.created_at
                  ? new Date(profile.created_at).toLocaleString("pt-BR")
                  : "—"
              }
            />
          </div>

          <div className="rounded-sm border border-destructive/40 bg-destructive/5 p-4 space-y-3">
            <div className="flex items-start gap-3">
              <Trash2 className="h-4 w-4 mt-0.5 shrink-0 text-destructive" />
              <div className="flex-1">
                <p className="text-sm font-semibold text-destructive">Zona de perigo</p>
                <p className="text-xs text-muted-foreground mt-0.5">
                  A exclusão é permanente. Registros de execução de benchmark que referenciam este
                  perfil permanecem, mas perdem o vínculo direto.
                </p>
              </div>
            </div>
            {!confirmDelete ? (
              <Button
                variant="destructive"
                onClick={() => setConfirmDelete(true)}
                className="gap-2 font-mono uppercase text-xs tracking-wider"
              >
                <Trash2 className="h-4 w-4" />
                Excluir perfil
              </Button>
            ) : (
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <span className="text-xs font-mono uppercase tracking-wider text-destructive">
                  Tem certeza?
                </span>
                <Button
                  variant="destructive"
                  size="sm"
                  onClick={handleDelete}
                  disabled={isDeleting}
                  className="gap-2 font-mono uppercase text-xs tracking-wider"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  {isDeleting ? "Excluindo..." : "Sim, excluir"}
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setConfirmDelete(false)}
                  disabled={isDeleting}
                  className="font-mono uppercase text-xs tracking-wider"
                >
                  Cancelar
                </Button>
              </div>
            )}
          </div>
        </div>
      ) : (
        <form
          onSubmit={handleSave}
          className="space-y-6 border border-border bg-card rounded-sm p-6 shadow-sm"
        >
          <div className="flex items-center justify-between pb-2 border-b border-border">
            <p className="font-mono uppercase text-xs tracking-wider text-muted-foreground">
              Editando perfil
            </p>
            <button
              type="button"
              onClick={cancelEdit}
              className="text-muted-foreground hover:text-foreground transition-colors"
              aria-label="Cancelar edição"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="space-y-2">
            <Label htmlFor="name" className="font-mono uppercase text-xs tracking-wider">
              Profile Name
            </Label>
            <Input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="font-mono"
              aria-invalid={!!fieldErrors.name}
            />
            {fieldErrors.name?.map((m, i) => (
              <p key={i} className="text-xs text-destructive flex items-center gap-1.5">
                <AlertCircle className="h-3 w-3" />
                {m}
              </p>
            ))}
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
              onClick={cancelEdit}
              disabled={isSaving}
              className="font-mono uppercase text-xs tracking-wider"
            >
              Cancelar
            </Button>
            <Button
              type="submit"
              disabled={isSaving}
              className="gap-2 font-bold uppercase tracking-wider text-xs border-2 border-primary"
            >
              <Save className="h-4 w-4" />
              {isSaving ? "Salvando..." : "Salvar alterações"}
            </Button>
          </div>
        </form>
      )}

      <div className="flex items-start gap-3 rounded-sm border border-border bg-secondary/30 p-4 text-xs text-muted-foreground">
        <Cpu className="h-4 w-4 mt-0.5 shrink-0 text-primary" />
        <p className="font-mono leading-relaxed">
          As alterações são validadas contra a capacidade real do host antes de persistir (US-04).
        </p>
      </div>
    </motion.div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 px-4 py-3">
      <span className="text-xs font-mono uppercase tracking-wider text-muted-foreground">
        {label}
      </span>
      <span className="text-sm font-mono font-semibold">{value}</span>
    </div>
  );
}