"use client";

import { cn } from "@/lib/utils";

type IsoVariant = "chip" | "brain" | "terminal";

function ChipLayers() {
  return (
    <div className="iso-rig">
      <div className="iso-layer iso-layer-c" />
      <div className="iso-layer iso-layer-b" />
      <div className="iso-layer iso-layer-a">
        <span className="iso-die" />
      </div>
    </div>
  );
}

function BrainLayers() {
  return (
    <div className="iso-rig iso-rig-brain">
      <div className="iso-hemisphere iso-hemisphere-c" />
      <div className="iso-hemisphere iso-hemisphere-b" />
      <div className="iso-hemisphere iso-hemisphere-a" />
    </div>
  );
}

function TerminalStack() {
  return (
    <div className="iso-rig iso-rig-term">
      <div className="iso-term-shadow" />
      <div className="iso-term">
        <div className="iso-term-bezel">
          <span />
          <span />
          <span />
        </div>
        <div className="iso-term-screen">
          <p>C:\EDGE&gt; run</p>
          <p className="iso-term-cursor">_</p>
        </div>
      </div>
    </div>
  );
}

export function IsoModel({
  variant,
  className,
  size = "md",
}: {
  variant: IsoVariant;
  className?: string;
  size?: "sm" | "md" | "lg";
}) {
  return (
    <div
      className={cn("iso-stage", `iso-stage-${size}`, className)}
      aria-hidden
    >
      {variant === "chip" && <ChipLayers />}
      {variant === "brain" && <BrainLayers />}
      {variant === "terminal" && <TerminalStack />}
    </div>
  );
}

export function InteractiveSoc({
  rotateX,
  rotateY,
}: {
  rotateX: number;
  rotateY: number;
}) {
  return (
    <div
      className="iso-stage iso-stage-hero"
      style={{
        transform: `rotateX(${rotateX}deg) rotateY(${rotateY}deg)`,
      }}
    >
      <div className="iso-rig iso-rig-hero">
        <div className="iso-layer iso-layer-c iso-hero-c" />
        <div className="iso-layer iso-layer-b iso-hero-b" />
        <div className="iso-layer iso-layer-a iso-hero-a">
          <div className="iso-soc-face">
            <span className="iso-soc-label">SOC</span>
            <span className="iso-soc-spec">4C / 4GB</span>
          </div>
        </div>
      </div>
    </div>
  );
}
