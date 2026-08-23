"use client";

import * as React from "react";
import { Cpu, MemoryStick } from "lucide-react";
import { fetchAPI } from "@/lib/api";

type HostInfo = { vcpus: number; ram_total_mb: number };

// Monitor minimalista e fixo com CPU/RAM totais do host onde o backend roda
// (via GET /hardware-profiles/host-info/). Some quando não há dados.
export function HostMonitor() {
  const [info, setInfo] = React.useState<HostInfo | null>(null);

  React.useEffect(() => {
    let mounted = true;
    fetchAPI("/hardware-profiles/host-info/")
      .then((d) => {
        if (mounted && d && typeof d.vcpus === "number") setInfo(d);
      })
      .catch(() => {
        /* silencioso: se o host-info falhar, o monitor simplesmente não aparece */
      });
    return () => {
      mounted = false;
    };
  }, []);

  if (!info) return null;

  const gb = Math.round(info.ram_total_mb / 1024);

  return (
    <div
      title="Recursos do host onde o backend está rodando"
      className="hidden h-9 shrink-0 items-center gap-2.5 rounded-sm border border-border bg-card/80 px-4 font-mono text-sm text-muted-foreground sm:flex"
    >
      <Cpu className="h-4 w-4 text-primary" />
      <span className="whitespace-nowrap">{info.vcpus} vCPU</span>
      <span className="text-border">|</span>
      <MemoryStick className="h-4 w-4 text-primary" />
      <span className="whitespace-nowrap">{gb} GB</span>
    </div>
  );
}
