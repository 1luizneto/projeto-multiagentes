"use client";

import React, { useState, useRef, useEffect } from "react";
import { motion, useMotionValue, useSpring, useTransform, MotionValue } from "framer-motion";
import { DashboardMetrics } from "@/lib/services/dashboard-service";

export interface RetroWorkstationProps {
  metrics: DashboardMetrics;
  className?: string;
}

interface IndustrialTagProps {
  serial: string;
  label: string;
  value: string;
  indicatorColor: "emerald" | "amber";
  x: MotionValue<number>;
  y: MotionValue<number>;
  className?: string;
}

function IndustrialScrew({ className = "" }: { className?: string }) {
  return (
    <div
      className={`relative flex items-center justify-center rounded-full industrial-screw border border-neutral-700/80 ${className}`}
      aria-hidden="true"
    >
      <div className="h-[1px] w-2/3 bg-neutral-950/90 rotate-45" />
    </div>
  );
}

function IndustrialTag({
  serial,
  label,
  value,
  indicatorColor,
  x,
  y,
  className = "",
}: IndustrialTagProps) {
  return (
    <motion.div
      style={{ x, y }}
      className={`rounded-sm border border-[#4a4740] bg-[#1a1918]/95 px-3 py-2 font-mono shadow-xl backdrop-blur-md transition-shadow hover:border-amber-500/50 ${className}`}
    >
      {/* 4 parafusos industriais nos cantos */}
      <div className="absolute top-1 left-1 h-1.5 w-1.5 rounded-full industrial-screw" />
      <div className="absolute top-1 right-1 h-1.5 w-1.5 rounded-full industrial-screw" />
      <div className="absolute bottom-1 left-1 h-1.5 w-1.5 rounded-full industrial-screw" />
      <div className="absolute bottom-1 right-1 h-1.5 w-1.5 rounded-full industrial-screw" />

      {/* Cabeçalho da plaqueta */}
      <div className="flex items-center justify-between gap-3 text-[8px] uppercase tracking-widest text-neutral-400">
        <span>{serial}</span>
        <div
          className={`h-1.5 w-1.5 rounded-full ${
            indicatorColor === "emerald"
              ? "bg-emerald-400 shadow-[0_0_6px_#34d399] animate-pulse"
              : "bg-amber-400 shadow-[0_0_6px_#f59e0b] animate-pulse"
          }`}
        />
      </div>

      {/* Rótulo */}
      <p className="mt-0.5 text-[9px] uppercase tracking-[0.2em] text-neutral-400">
        {label}
      </p>

      {/* Valor */}
      <p className="text-sm font-semibold tracking-tight text-neutral-100 font-mono">
        {value}
      </p>
    </motion.div>
  );
}

export function RetroWorkstation({ metrics, className = "" }: RetroWorkstationProps) {
  const [turbo, setTurbo] = useState(true);
  const containerRef = useRef<HTMLDivElement>(null);

  // Valores de movimento do mouse para efeito de paralaxe 3D
  const mx = useMotionValue(0);
  const my = useMotionValue(0);

  const sx = useSpring(mx, { stiffness: 120, damping: 18 });
  const sy = useSpring(my, { stiffness: 120, damping: 18 });

  // Rotação sutil da estação de trabalho
  const rotateY = useTransform(sx, [-0.5, 0.5], [-8, 8]);
  const rotateX = useTransform(sy, [-0.5, 0.5], [6, -6]);

  // Paralaxe das tags flutuantes em diferentes profundidades
  const parallaxFarX = useTransform(sx, [-0.5, 0.5], [14, -14]);
  const parallaxFarY = useTransform(sy, [-0.5, 0.5], [10, -10]);
  const parallaxNearX = useTransform(sx, [-0.5, 0.5], [-16, 16]);
  const parallaxNearY = useTransform(sy, [-0.5, 0.5], [-12, 12]);
  const parallaxMidX = useTransform(sx, [-0.5, 0.5], [10, -10]);
  const parallaxMidY = useTransform(sy, [-0.5, 0.5], [-14, 14]);

  // Rastreamento suave do mouse no container ou na janela
  useEffect(() => {
    const handleGlobalMouseMove = (e: MouseEvent) => {
      if (!containerRef.current) return;
      const rect = containerRef.current.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const dx = Math.max(-0.5, Math.min(0.5, (e.clientX - cx) / (window.innerWidth || 1)));
      const dy = Math.max(-0.5, Math.min(0.5, (e.clientY - cy) / (window.innerHeight || 1)));
      mx.set(dx);
      my.set(dy);
    };

    window.addEventListener("mousemove", handleGlobalMouseMove, { passive: true });
    return () => window.removeEventListener("mousemove", handleGlobalMouseMove);
  }, [mx, my]);

  const handleContainerMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    mx.set((e.clientX - rect.left) / rect.width - 0.5);
    my.set((e.clientY - rect.top) / rect.height - 0.5);
  };

  const handleContainerMouseLeave = () => {
    mx.set(0);
    my.set(0);
  };

  // Valores das plaquetas de telemetria
  const tpsFormatted = metrics.averageTps !== null && metrics.averageTps !== undefined
    ? `${metrics.averageTps.toFixed(1)} tok/s`
    : "—";

  const ttftFormatted = metrics.averageTtft !== null && metrics.averageTtft !== undefined
    ? `${metrics.averageTtft.toFixed(2)} s`
    : "—";

  const ramFormatted = metrics.peakRamGb !== null && metrics.peakRamGb !== undefined
    ? `${metrics.peakRamGb.toFixed(1)} GB`
    : "—";

  return (
    <div
      ref={containerRef}
      onMouseMove={handleContainerMouseMove}
      onMouseLeave={handleContainerMouseLeave}
      className={`relative flex w-full max-w-[580px] items-center justify-center select-none py-6 px-3 sm:px-6 ${className}`}
    >
      {/* 1. Tag Flutuante de TPS Médio (Superior Esquerda) */}
      <IndustrialTag
        serial="TLM // 01"
        label="TPS Médio"
        value={tpsFormatted}
        indicatorColor="emerald"
        x={parallaxFarX}
        y={parallaxFarY}
        className="absolute -top-2 left-1 sm:-left-3 z-30 pointer-events-none"
      />

      {/* 2. Tag Flutuante de TTFT Médio (Superior Direita) */}
      <IndustrialTag
        serial="TLM // 02"
        label="TTFT Médio"
        value={ttftFormatted}
        indicatorColor="amber"
        x={parallaxNearX}
        y={parallaxNearY}
        className="absolute top-8 right-1 sm:-right-4 z-30 pointer-events-none"
      />

      {/* 3. Tag Flutuante de RAM de Pico (Inferior Esquerda) */}
      <IndustrialTag
        serial="TLM // 03"
        label="RAM de Pico"
        value={ramFormatted}
        indicatorColor="emerald"
        x={parallaxMidX}
        y={parallaxMidY}
        className="absolute -bottom-3 left-4 sm:left-8 z-30 pointer-events-none"
      />

      {/* Estação de Trabalho CRT com inclinação 3D */}
      <motion.div
        style={{ rotateX, rotateY }}
        className="relative w-full transform-gpu transition-shadow duration-300"
      >
        {/* Gabinete Industrial dos Anos 90 (Tons grafite e bronze escuro) */}
        <div className="relative rounded-2xl border-2 border-[#3d3a34] bg-[#22211e] p-3.5 sm:p-5 shadow-[0_20px_40px_rgba(0,0,0,0.7),inset_0_1px_1px_rgba(255,255,255,0.12),inset_0_-2px_4px_rgba(0,0,0,0.6)]">
          {/* Parafusos industriais nos 4 cantos do chassi */}
          <IndustrialScrew className="absolute top-2.5 left-2.5 h-3.5 w-3.5 z-20" />
          <IndustrialScrew className="absolute top-2.5 right-2.5 h-3.5 w-3.5 z-20" />
          <IndustrialScrew className="absolute bottom-2.5 left-2.5 h-3.5 w-3.5 z-20" />
          <IndustrialScrew className="absolute bottom-2.5 right-2.5 h-3.5 w-3.5 z-20" />

          {/* Topo do gabinete: Aletas mecânicas de ventilação e placa do fabricante */}
          <div className="mb-3 flex items-center justify-between px-3 pt-0.5">
            {/* Placa metálica de especificações */}
            <div className="flex items-center gap-1.5 font-mono text-[8px] sm:text-[9px] tracking-[0.18em] uppercase text-neutral-400">
              <span className="h-1.5 w-1.5 bg-amber-500/80 rounded-sm" />
              <span>BM-RTX // WORKSTATION v3.4</span>
            </div>

            {/* Aletas de ventilação mecânicas */}
            <div className="flex items-center gap-1">
              {[...Array(7)].map((_, i) => (
                <div
                  key={i}
                  className="h-1 w-3 sm:w-5 rounded-full bg-[#11100f] shadow-[inset_0_1px_2px_rgba(0,0,0,0.9),0_1px_0_rgba(255,255,255,0.06)]"
                />
              ))}
            </div>
          </div>

          {/* Moldura do Monitor CRT (Bisel cinza-grafite escuro) */}
          <div className="relative rounded-xl border border-[#2e2c28] bg-[#171615] p-2.5 sm:p-3.5 shadow-[inset_0_3px_8px_rgba(0,0,0,0.85)]">
            {/* Parafusos de montagem do tubo CRT */}
            <div className="absolute top-1.5 left-2 h-2 w-2 rounded-full industrial-screw opacity-60" />
            <div className="absolute top-1.5 right-2 h-2 w-2 rounded-full industrial-screw opacity-60" />
            <div className="absolute bottom-1.5 left-2 h-2 w-2 rounded-full industrial-screw opacity-60" />
            <div className="absolute bottom-1.5 right-2 h-2 w-2 rounded-full industrial-screw opacity-60" />

            {/* Tela CRT de vidro côncavo de fósforo */}
            <div className="relative min-h-[195px] sm:min-h-[220px] overflow-hidden rounded-lg border border-[#1f261f] bg-[#090d09] p-3 sm:p-4 crt-screen-shadow">
              {/* Linhas de varredura (scanlines) */}
              <div className="absolute inset-0 crt-scanlines z-10" />

              {/* Reflexo de vidro anti-reflexo 90s */}
              <div className="absolute inset-0 bg-gradient-to-br from-white/[0.05] via-transparent to-transparent pointer-events-none z-10 rounded-lg" />

              {/* Conteúdo do Terminal Black-Mesa / Edge SLM */}
              <div className="relative z-0 font-mono text-[10px] sm:text-[11.5px] leading-relaxed tracking-wider crt-phosphor-green">
                <p className="text-amber-400 font-bold [text-shadow:0_0_6px_rgba(251,191,36,0.6)]">
                  BLACK-MESA EDGE RUNTIME v3.4 (C)1996
                </p>

                <div className="mt-1.5 space-y-0.5 sm:space-y-1">
                  <p>
                    <span className="text-neutral-400">MEM_CHECK : </span>
                    <span>{metrics.peakRamGb ? `${metrics.peakRamGb.toFixed(1)} GB` : "4.0 GB"} OK</span>
                  </p>
                  <p>
                    <span className="text-neutral-400">SLM_MODELS: </span>
                    <span>{metrics.downloadedModels} INSTALLED / {metrics.totalModels} IN REPO</span>
                  </p>
                  <p>
                    <span className="text-neutral-400">BENCHMARKS: </span>
                    <span>{metrics.completedBenchmarks} EXECUTED</span>
                  </p>
                  <p>
                    <span className="text-neutral-400">TELEMETRY : </span>
                    <span className="text-amber-300 [text-shadow:0_0_4px_rgba(253,230,138,0.5)]">
                      {metrics.formattedTokens} TOKENS LOGGED
                    </span>
                  </p>
                  <p>
                    <span className="text-neutral-400">SYS_BUS   : </span>
                    <span className={turbo ? "text-amber-400 font-semibold" : "text-emerald-400"}>
                      {turbo ? "66 MHz [TURBO ACTIVE]" : "33 MHz [STANDARD]"}
                    </span>
                  </p>
                </div>

                {/* Linha de comando com cursor de bloco piscante */}
                <div className="mt-2.5 flex items-center font-mono text-emerald-300">
                  <span>C:\EDGE\BENCH&gt; run_telemetry.sys</span>
                  <span className="crt-block-cursor ml-0.5 text-emerald-400 font-bold">█</span>
                </div>
              </div>
            </div>

            {/* Controles inferiores do monitor (Dials mecânicos) */}
            <div className="mt-2 flex items-center justify-between px-2 text-[7px] sm:text-[8px] font-mono uppercase text-neutral-500">
              <div className="flex items-center gap-3">
                <div className="flex items-center gap-1">
                  <span className="h-1.5 w-1.5 rounded-full bg-neutral-700 border border-neutral-600" />
                  <span>BRIGHT</span>
                </div>
                <div className="flex items-center gap-1">
                  <span className="h-1.5 w-1.5 rounded-full bg-neutral-700 border border-neutral-600" />
                  <span>CONTRAST</span>
                </div>
              </div>

              <div className="flex items-center gap-1.5 tracking-widest text-neutral-400">
                <span className="h-1 w-1 rounded-full bg-emerald-500" />
                <span>CRT COLOR 15&quot;</span>
              </div>
            </div>
          </div>

          {/* Painel de Controle Inferior (Hardware Anos 90) */}
          <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2.5 rounded-lg border border-[#2f2c27] bg-[#1a1917] px-3 py-2 shadow-inner">
            {/* 1. Display Digital de 7 Segmentos (Clock / Speed) */}
            <div className="flex items-center gap-2">
              <div className="rounded border border-[#38352d] bg-[#0c0c0b] px-2.5 py-1 shadow-[inset_0_2px_4px_rgba(0,0,0,0.9)]">
                <div className="text-[7px] font-mono tracking-widest uppercase text-neutral-400 mb-0.5">
                  BUS SPEED
                </div>
                <div className="relative flex items-baseline">
                  {/* Segmentos apagados de fundo (ghosting autêntico) */}
                  <span
                    aria-hidden="true"
                    className="seven-segment absolute inset-0 text-amber-950/20 text-lg sm:text-xl font-bold select-none"
                  >
                    88
                  </span>
                  {/* Segmentos ativos */}
                  <span className="seven-segment relative text-lg sm:text-xl font-bold text-amber-500 [text-shadow:0_0_8px_rgba(245,158,11,0.85)]">
                    {turbo ? "66" : "33"}
                  </span>
                  <span className="ml-1 text-[9px] font-mono text-amber-600/90 font-semibold">
                    MHz
                  </span>
                </div>
              </div>
            </div>

            {/* 2. Botão TURBO Mecânico com LED Âmbar */}
            <button
              type="button"
              onClick={() => setTurbo((prev) => !prev)}
              aria-label={turbo ? "Desativar modo Turbo" : "Ativar modo Turbo"}
              className="group relative flex items-center gap-2.5 rounded-sm border-t border-l border-[#59554d] border-b-2 border-r-2 border-[#12110f] bg-gradient-to-b from-[#33312c] to-[#24231f] px-2.5 py-1.5 text-left font-mono active:translate-y-0.5 active:border-b active:border-r transition-transform cursor-pointer shadow hover:brightness-110"
            >
              <div className="flex flex-col">
                <span className="text-[7px] tracking-widest text-neutral-400 uppercase">
                  SWITCH
                </span>
                <span className="text-[10px] font-bold tracking-wider text-neutral-200">
                  TURBO
                </span>
              </div>
              {/* LED Âmbar frontal do Turbo */}
              <div
                className={`h-2.5 w-2.5 rounded-full transition-all duration-300 ${
                  turbo
                    ? "bg-amber-400 shadow-[0_0_10px_#f59e0b,0_0_4px_#fbbf24]"
                    : "bg-amber-950/40 border border-amber-900/40"
                }`}
              />
            </button>

            {/* 3. Indicador POWER com LED Verde Contínuo */}
            <div className="flex items-center gap-2 rounded-sm border border-[#33312c] bg-[#141312] px-2.5 py-1.5 font-mono">
              <div className="flex flex-col">
                <span className="text-[7px] tracking-widest text-neutral-400 uppercase">
                  POWER
                </span>
                <span className="text-[10px] font-bold tracking-wider text-neutral-300">
                  ONLINE
                </span>
              </div>
              {/* LED Verde Contínuo */}
              <div className="h-2.5 w-2.5 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399,0_0_3px_#4ade80]" />
            </div>

            {/* 4. Slot de Disquete 3.5" (1.44 MB) para autenticidade anos 90 */}
            <div className="hidden sm:flex flex-col justify-center gap-1 rounded border border-[#2b2925] bg-[#11100f] px-2.5 py-1 shadow-inner">
              <div className="flex items-center justify-between text-[7px] text-neutral-400 tracking-wider">
                <span>FDD 3.5&quot;</span>
                <span className="h-1 w-1 rounded-full bg-emerald-500/80" />
              </div>
              <div className="h-1 w-16 sm:w-20 rounded-full bg-black shadow-[inset_0_1px_1px_black]" />
            </div>
          </div>
        </div>
      </motion.div>
    </div>
  );
}

export default RetroWorkstation;
