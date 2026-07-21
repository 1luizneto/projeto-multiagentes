"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { toast } from "sonner";
import { ArrowLeft, Server } from "lucide-react";

import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { fetchAPI } from "@/lib/api";

export default function CreateHardwarePage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  const [name, setName] = useState("");
  const [vcpus, setVcpus] = useState("");
  const [ram, setRam] = useState("");
  const [ramUnit, setRamUnit] = useState<"GB" | "MB">("GB");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);

    try {
      await fetchAPI("/hardware-profiles/", {
        method: "POST",
        body: JSON.stringify({
          name,
          vcpus: parseInt(vcpus),
          ram_value: parseFloat(ram),
          ram_unit: ramUnit,
        }),
      });
      toast.success("Perfil criado com sucesso!");
      router.push("/hardware"); // Volta para a listagem
    } catch (error: any) {
      toast.error("Erro ao criar", { description: error.message });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="p-6 md:p-12 max-w-3xl mx-auto space-y-6">
      <div className="flex items-center gap-4 mb-6">
        <Link href="/hardware">
          <Button variant="outline" size="icon"><ArrowLeft className="h-4 w-4" /></Button>
        </Link>
        <h1 className="text-3xl font-bold tracking-tight text-foreground">Novo Perfil de Hardware</h1>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Server className="h-5 w-5 text-primary" /> Especificações
          </CardTitle>
          <CardDescription>Defina as restrições computacionais do dispositivo.</CardDescription>
        </CardHeader>
        <form onSubmit={handleSubmit}>
          <CardContent className="space-y-4">
            <div className="space-y-2">
              <Label>Nome do Dispositivo</Label>
              <Input required value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex: Raspberry Pi 5" />
            </div>
            
            <div className="space-y-2">
              <Label>Número de vCPUs</Label>
              <Input required type="number" min="1" value={vcpus} onChange={(e) => setVcpus(e.target.value)} />
            </div>

            <div className="space-y-2">
              <Label>Memória RAM</Label>
              <div className="flex gap-2">
                <Input className="flex-1" required type="number" step="any" min="0.1" value={ram} onChange={(e) => setRam(e.target.value)} />
                <Select value={ramUnit} onValueChange={(v: "GB" | "MB") => setRamUnit(v)}>
                  <SelectTrigger className="w-[100px]"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="GB">GB</SelectItem>
                    <SelectItem value="MB">MB</SelectItem>
                  </SelectContent>
                </Select>
              </div>
            </div>
          </CardContent>
          <CardFooter className="flex justify-end gap-2 bg-secondary/20 pt-4">
            <Link href="/hardware">
              <Button type="button" variant="ghost">Cancelar</Button>
            </Link>
            <Button type="submit" disabled={isSubmitting}>Salvar Perfil</Button>
          </CardFooter>
        </form>
      </Card>
    </div>
  );
}