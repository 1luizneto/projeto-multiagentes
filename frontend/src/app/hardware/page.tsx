"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { toast } from "sonner";
import { Server, LayoutGrid, List as ListIcon, Plus, Cpu, HardDrive } from "lucide-react";

import { Card, CardContent } from "@/components/ui/card";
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
}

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
    <div className="p-6 md:p-12 max-w-7xl mx-auto space-y-8">
      <header className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 border-b border-border pb-6">
        <div>
          <h1 className="text-3xl font-bold tracking-tight flex items-center gap-2">
            <Server className="h-8 w-8 text-primary" />
            Perfis de Hardware
          </h1>
          <p className="text-muted-foreground mt-1">Gerencie as configurações de dispositivos de borda.</p>
        </div>
        
        <div className="flex items-center gap-2">
          {/* Toggle de Visualização */}
          <div className="flex items-center bg-secondary p-1 rounded-md">
            <Button
              variant={viewMode === "list" ? "default" : "ghost"}
              size="icon"
              className="h-8 w-8"
              onClick={() => setViewMode("list")}
            >
              <ListIcon className="h-4 w-4" />
            </Button>
            <Button
              variant={viewMode === "grid" ? "default" : "ghost"}
              size="icon"
              className="h-8 w-8"
              onClick={() => setViewMode("grid")}
            >
              <LayoutGrid className="h-4 w-4" />
            </Button>
          </div>
          
          <Link href="/hardware/novo">
            <Button className="gap-2">
              <Plus className="h-4 w-4" /> Novo Perfil
            </Button>
          </Link>
        </div>
      </header>

      {isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-4">
          {[1, 2, 3].map((i) => <Skeleton key={i} className="h-32 w-full rounded-xl" />)}
        </div>
      ) : profiles.length === 0 ? (
        <div className="text-center py-12">
          <p className="text-muted-foreground">Nenhum hardware cadastrado.</p>
        </div>
      ) : viewMode === "grid" ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          {profiles.map((profile) => (
            <Link key={profile.id} href={`/hardware/${profile.id}`}>
              <Card className="hover:border-primary/50 transition-colors cursor-pointer group">
                <CardContent className="p-6 flex flex-col items-center text-center space-y-4">
                  <div className="p-4 bg-primary/10 rounded-full group-hover:scale-110 transition-transform">
                    <Server className="h-8 w-8 text-primary" />
                  </div>
                  <div>
                    <h3 className="font-semibold text-lg">{profile.name}</h3>
                    <div className="flex items-center justify-center gap-3 text-sm text-muted-foreground mt-2">
                      <span className="flex items-center gap-1"><Cpu className="h-4 w-4"/> {profile.vcpus}</span>
                      <span className="flex items-center gap-1"><HardDrive className="h-4 w-4"/> {profile.ram_display}</span>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      ) : (
        <div className="border rounded-md">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Nome</TableHead>
                <TableHead>vCPUs</TableHead>
                <TableHead>RAM</TableHead>
                <TableHead className="text-right">Ação</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {profiles.map((profile) => (
                <TableRow key={profile.id}>
                  <TableCell className="font-medium">{profile.name}</TableCell>
                  <TableCell>{profile.vcpus}</TableCell>
                  <TableCell>{profile.ram_display}</TableCell>
                  <TableCell className="text-right">
                    <Link href={`/hardware/${profile.id}`}>
                      <Button variant="ghost" size="sm">Detalhes</Button>
                    </Link>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </div>
  );
}