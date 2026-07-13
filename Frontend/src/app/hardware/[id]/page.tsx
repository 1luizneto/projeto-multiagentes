"use client";

import React, { useState, useEffect } from "react";
import { useParams, useRouter } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import { ArrowLeft, Trash2, Edit2, Save } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { fetchAPI } from "@/lib/api";

export default function HardwareDetailPage() {
  const params = useParams();
  const router = useRouter();
  const id = params.id as string;

  const [isLoading, setIsLoading] = useState(true);
  const [isSaving, setIsSaving] = useState(false);

  // Estado para os campos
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
      toast.error("Perfil não encontrado.");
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
      toast.success("Perfil atualizado com sucesso!");
    } catch (error: any) {
      toast.error("Erro ao atualizar", { description: error.message });
    } finally {
      setIsSaving(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm("Deseja realmente excluir este perfil? Os benchmarks antigos não serão afetados.")) return;

    try {
      await fetchAPI(`/hardware-profiles/${id}/?confirm=true`, { method: "DELETE" });
      toast.success("Perfil excluído.");
      router.push("/hardware");
    } catch (error: any) {
      toast.error("Erro na exclusão", { description: error.message });
    }
  };

  if (isLoading) return <div className="p-12 text-center">Carregando detalhes...</div>;

  return (
    <div className="p-6 md:p-12 max-w-3xl mx-auto space-y-6">
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center gap-4">
          <Link href="/hardware">
            <Button variant="outline" size="icon"><ArrowLeft className="h-4 w-4" /></Button>
          </Link>
          <h1 className="text-3xl font-bold tracking-tight text-foreground">Detalhes do Hardware</h1>
        </div>
        <Button variant="destructive" onClick={handleDelete} className="gap-2">
          <Trash2 className="h-4 w-4" /> Excluir
        </Button>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2"><Edit2 className="h-5 w-5 text-primary" /> Editar Perfil</CardTitle>
          <CardDescription>ID no sistema: #{id}</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label>Nome do Dispositivo</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="space-y-2">
            <Label>Número de vCPUs</Label>
            <Input type="number" min="1" value={vcpus} onChange={(e) => setVcpus(e.target.value)} />
          </div>
          <div className="space-y-2">
            <Label>Memória RAM</Label>
            <div className="flex gap-2">
              <Input className="flex-1" type="number" step="any" min="0.1" value={ram} onChange={(e) => setRam(e.target.value)} />
              <Select value={ramUnit} onValueChange={(v: "GB" | "MB") => setRamUnit(v)}>
                <SelectTrigger className="w-[100px]"><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="GB">GB</SelectItem>
                  <SelectItem value="MB">MB</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>

          <div className="pt-4 flex justify-end">
            <Button onClick={handleUpdate} disabled={isSaving} className="gap-2">
              <Save className="h-4 w-4" /> Atualizar Configurações
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
