"use client";

import { cn } from "@/lib/utils";

type IsoVariant = "chip" | "brain" | "terminal";

interface IsoComponentProps {
  size?: "sm" | "md" | "lg";
}

const sizeClasses: Record<"sm" | "md" | "lg", string> = {
  sm: "max-h-[82px] max-w-[130px]",
  md: "max-h-[120px] max-w-[190px]",
  lg: "max-h-[165px] max-w-[250px]",
};

/**
 * ChipLayers (variant="chip" para Hardware):
 * Microprocessador cerâmico clássico dos anos 90 em projeção isométrica
 * (estilo Pentium Pro / Alpha / SPARC). Pacote cerâmico com pinos dourados PGA
 * visíveis na borda inferior, dissipador metálico central com serigrafia técnica
 * (EDGE-CORE // REV-1996 // x86-SLM), capacitores de montagem em superfície e LED de barramento piscante.
 */
function ChipLayers({ size = "md" }: IsoComponentProps) {
  // Pinos dourados PGA calculados ao longo das bordas inferiores em projeção isométrica
  const leftPins = Array.from({ length: 8 }, (_, i) => {
    const t = 0.14 + i * 0.105;
    const x = 48 + 72 * t;
    const y = 96 + 38 * t;
    return { x: Math.round(x), y: Math.round(y) };
  });

  const rightPins = Array.from({ length: 8 }, (_, i) => {
    const t = 0.08 + i * 0.105;
    const x = 120 + 72 * t;
    const y = 134 - 38 * t;
    return { x: Math.round(x), y: Math.round(y) };
  });

  return (
    <svg
      viewBox="0 0 240 180"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn(
        "w-full h-auto select-none transition-transform duration-300 drop-shadow-md group-hover:scale-105",
        sizeClasses[size]
      )}
      aria-hidden="true"
    >
      <defs>
        {/* Gradientes da cerâmica */}
        <linearGradient id="chipCeramicTop" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#32343a" />
          <stop offset="60%" stopColor="#24262b" />
          <stop offset="100%" stopColor="#1a1b1f" />
        </linearGradient>

        <linearGradient id="chipCeramicLeft" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#1a1b1e" />
          <stop offset="100%" stopColor="#101113" />
        </linearGradient>

        <linearGradient id="chipCeramicRight" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#292b30" />
          <stop offset="100%" stopColor="#1c1d21" />
        </linearGradient>

        {/* Gradiente ouro para pinos PGA e borda do die */}
        <linearGradient id="chipGoldPin" x1="0%" y1="0%" x2="0%" y2="100%">
          <stop offset="0%" stopColor="#fbbf24" />
          <stop offset="40%" stopColor="#fde047" />
          <stop offset="85%" stopColor="#d97706" />
          <stop offset="100%" stopColor="#78350f" />
        </linearGradient>

        <linearGradient id="chipGoldRim" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#fde047" />
          <stop offset="50%" stopColor="#d97706" />
          <stop offset="100%" stopColor="#92400e" />
        </linearGradient>

        {/* Gradiente metálico níquel/titânio para o dissipador */}
        <linearGradient id="chipDieSurface" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#475569" />
          <stop offset="35%" stopColor="#64748b" />
          <stop offset="70%" stopColor="#334155" />
          <stop offset="100%" stopColor="#1e293b" />
        </linearGradient>

        {/* Filtros de sombra suave */}
        <filter id="chipShadow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="5" />
        </filter>
      </defs>

      {/* Sombra de projeção no soquete */}
      <polygon
        points="120,68 196,108 120,146 44,108"
        fill="rgba(0,0,0,0.4)"
        filter="url(#chipShadow)"
      />

      {/* Pinos dourados PGA traseiros / internos */}
      {leftPins.map((p, i) => (
        <line
          key={`pin-in-l-${i}`}
          x1={p.x - 2}
          y1={p.y - 3}
          x2={p.x - 2}
          y2={p.y + 4}
          stroke="url(#chipGoldPin)"
          strokeWidth="1.8"
          strokeLinecap="round"
          opacity="0.75"
        />
      ))}
      {rightPins.map((p, i) => (
        <line
          key={`pin-in-r-${i}`}
          x1={p.x + 2}
          y1={p.y - 3}
          x2={p.x + 2}
          y2={p.y + 4}
          stroke="url(#chipGoldPin)"
          strokeWidth="1.8"
          strokeLinecap="round"
          opacity="0.75"
        />
      ))}

      {/* Pinos dourados PGA frontais (salientes embaixo da cerâmica) */}
      {leftPins.map((p, i) => (
        <line
          key={`pin-front-l-${i}`}
          x1={p.x}
          y1={p.y}
          x2={p.x}
          y2={p.y + 7}
          stroke="url(#chipGoldPin)"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      ))}
      {rightPins.map((p, i) => (
        <line
          key={`pin-front-r-${i}`}
          x1={p.x}
          y1={p.y}
          x2={p.x}
          y2={p.y + 7}
          stroke="url(#chipGoldPin)"
          strokeWidth="2.2"
          strokeLinecap="round"
        />
      ))}

      {/* Corpo Cerâmico - Extrusão Lateral Esquerda */}
      <polygon
        points="48,86 120,124 120,134 48,96"
        fill="url(#chipCeramicLeft)"
        stroke="#101113"
        strokeWidth="0.8"
      />

      {/* Corpo Cerâmico - Extrusão Lateral Direita */}
      <polygon
        points="120,124 192,86 192,96 120,134"
        fill="url(#chipCeramicRight)"
        stroke="#18191c"
        strokeWidth="0.8"
      />

      {/* Corpo Cerâmico - Face Superior */}
      <polygon
        points="120,48 192,86 120,124 48,86"
        fill="url(#chipCeramicTop)"
        stroke="#475569"
        strokeWidth="1"
      />

      {/* Indicador de Pino 1 (Triângulo Dourado no canto cerâmico) */}
      <polygon
        points="54,86 64,81 64,91"
        fill="#fbbf24"
        stroke="#d97706"
        strokeWidth="0.5"
      />

      {/* Trilhas de Circuito e Pontos de Teste Dourados */}
      <g stroke="#d97706" strokeWidth="0.8" strokeOpacity="0.5" fill="none">
        <path d="M 64 80 L 80 88 M 58 83 L 74 91 M 74 62 L 90 70 M 166 64 L 150 72 M 176 77 L 160 85 M 154 108 L 138 100 M 86 112 L 102 104" />
        <circle cx="80" cy="88" r="1.2" fill="#f59e0b" stroke="none" />
        <circle cx="74" cy="91" r="1.2" fill="#f59e0b" stroke="none" />
        <circle cx="150" cy="72" r="1.2" fill="#f59e0b" stroke="none" />
        <circle cx="160" cy="85" r="1.2" fill="#f59e0b" stroke="none" />
        <circle cx="138" cy="100" r="1.2" fill="#f59e0b" stroke="none" />
      </g>

      {/* Capacitores Cerâmicos SMD de Desacoplamento */}
      {/* SMD 1 (Superior Esquerdo) */}
      <g transform="translate(82, 74)">
        <polygon points="-4,-2 4,2 2,4 -6,0" fill="#92400e" />
        <polygon points="-6,0 -4,-2 -2,-1 -4,1" fill="#e2e8f0" />
        <polygon points="2,2 4,2 6,3 4,4" fill="#e2e8f0" />
      </g>
      {/* SMD 2 (Inferior Esquerdo) */}
      <g transform="translate(82, 98)">
        <polygon points="-4,-2 4,2 2,4 -6,0" fill="#92400e" />
        <polygon points="-6,0 -4,-2 -2,-1 -4,1" fill="#e2e8f0" />
        <polygon points="2,2 4,2 6,3 4,4" fill="#e2e8f0" />
      </g>
      {/* SMD 3 (Superior Direito) */}
      <g transform="translate(156, 74)">
        <polygon points="-4,2 4,-2 6,0 -2,4" fill="#92400e" />
        <polygon points="-4,2 -2,4 0,3 -2,1" fill="#e2e8f0" />
        <polygon points="4,-2 6,0 4,1 2,-1" fill="#e2e8f0" />
      </g>
      {/* SMD 4 (Inferior Direito) */}
      <g transform="translate(156, 98)">
        <polygon points="-4,2 4,-2 6,0 -2,4" fill="#92400e" />
        <polygon points="-4,2 -2,4 0,3 -2,1" fill="#e2e8f0" />
        <polygon points="4,-2 6,0 4,1 2,-1" fill="#e2e8f0" />
      </g>

      {/* Dissipador Central / Placa Condutora (Die IHS) */}
      {/* Extrusão lateral esquerda do die */}
      <polygon
        points="78,84 120,106 120,110 78,88"
        fill="#1e293b"
        stroke="#0f172a"
        strokeWidth="0.5"
      />
      {/* Extrusão lateral direita do die */}
      <polygon
        points="120,106 162,84 162,88 120,110"
        fill="#334155"
        stroke="#0f172a"
        strokeWidth="0.5"
      />
      {/* Face superior do die metálico */}
      <polygon
        points="120,62 162,84 120,106 78,84"
        fill="url(#chipDieSurface)"
        stroke="url(#chipGoldRim)"
        strokeWidth="1.2"
      />

      {/* Moldura dourada interna do die */}
      <polygon
        points="120,65 158,84 120,103 82,84"
        fill="none"
        stroke="#d97706"
        strokeWidth="0.6"
        strokeOpacity="0.6"
      />

      {/* Serigrafia Técnica do Microprocessador em Projeção Isométrica */}
      <g transform="matrix(0.7071, 0.3536, -0.7071, 0.3536, 120, 84)">
        <text
          x="0"
          y="-7"
          textAnchor="middle"
          fill="#f8fafc"
          fontFamily="monospace"
          fontSize="6.5"
          fontWeight="bold"
          letterSpacing="0.08em"
        >
          EDGE-CORE
        </text>
        <text
          x="0"
          y="1"
          textAnchor="middle"
          fill="#cbd5e1"
          fontFamily="monospace"
          fontSize="5"
          letterSpacing="0.05em"
        >
          REV-1996 // x86-SLM
        </text>
        <text
          x="0"
          y="8"
          textAnchor="middle"
          fill="#94a3b8"
          fontFamily="monospace"
          fontSize="4.2"
          letterSpacing="0.05em"
        >
          MALAYSIA · 66MHz
        </text>
        <text
          x="0"
          y="14"
          textAnchor="middle"
          fill="#64748b"
          fontFamily="monospace"
          fontSize="3.5"
          letterSpacing="0.05em"
        >
          [PGA-296] · C96
        </text>
      </g>

      {/* LED de Atividade do Barramento (Bus Activity) */}
      <g transform="translate(104, 116)">
        <polygon
          points="-4,-2 4,2 2,4 -6,0"
          fill="#09090b"
          stroke="#334155"
          strokeWidth="0.5"
        />
        <polygon
          points="-3,-1 3,2 1,3 -5,0"
          fill="#16a34a"
        />
        <circle
          cx="-1"
          cy="1"
          r="5.5"
          fill="#4ade80"
          opacity="0.45"
          className="iso-bus-led"
        />
        <text
          x="-12"
          y="2"
          fill="#94a3b8"
          fontSize="4.5"
          fontFamily="monospace"
          fontWeight="bold"
        >
          ACT
        </text>
      </g>
    </svg>
  );
}

/**
 * BrainLayers (variant="brain" para Benchmarks):
 * Malha de tensores isométrica vetorial estilo wireframe dos anos 90
 * (computação gráfica 3D dos anos 90 / Silicon Graphics / benchmark CAD).
 * Camadas empilhadas (Embeddings, Attention, FFN) com nós de processamento
 * conectados por vetores com fluxo de pulso de dados.
 */
function BrainLayers({ size = "md" }: IsoComponentProps) {
  // Configuração das 3 camadas de tensores SLM
  const layers = [
    { y: 126, label: "L0: EMBED (512D)", color: "#10b981", stroke: "#059669" },
    { y: 86, label: "L1: ATTN (8-HEAD)", color: "#06b6d4", stroke: "#0284c7" },
    { y: 46, label: "L2: FFN (2048D)", color: "#f59e0b", stroke: "#d97706" },
  ];

  return (
    <svg
      viewBox="0 0 240 180"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn(
        "w-full h-auto select-none transition-transform duration-300 drop-shadow-md group-hover:scale-105",
        sizeClasses[size]
      )}
      aria-hidden="true"
    >
      <defs>
        {/* Gradiente vertical para conduítes de tensores */}
        <linearGradient id="synapseGrad" x1="0%" y1="100%" x2="0%" y2="0%">
          <stop offset="0%" stopColor="#10b981" />
          <stop offset="50%" stopColor="#06b6d4" />
          <stop offset="100%" stopColor="#f59e0b" />
        </linearGradient>

        <linearGradient id="planeBgGrad" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#0f172a" stopOpacity="0.45" />
          <stop offset="100%" stopColor="#1e293b" stopOpacity="0.25" />
        </linearGradient>
      </defs>

      {/* Cantoneiras HUD de Interface CAD anos 90 */}
      <g stroke="#0284c7" strokeWidth="1" strokeOpacity="0.6">
        <path d="M 18 24 L 18 18 L 24 18" />
        <path d="M 222 24 L 222 18 L 216 18" />
        <path d="M 18 156 L 18 162 L 24 162" />
        <path d="M 222 156 L 222 162 L 216 162" />
      </g>

      {/* Telemetria de Cabeçalho CAD */}
      <text
        x="22"
        y="14"
        fill="#38bdf8"
        fontSize="5.5"
        fontFamily="monospace"
        fontWeight="bold"
        letterSpacing="0.08em"
      >
        CAD: TENSOR-LATTICE // SGI-GL
      </text>
      <text
        x="218"
        y="14"
        textAnchor="end"
        fill="#64748b"
        fontSize="5.5"
        fontFamily="monospace"
      >
        IRIX 6.5 // 60FPS
      </text>

      {/* Tríade de Eixos de Coordenadas Isométricas (X, Y, Z) */}
      <g transform="translate(24, 154)" stroke="#64748b" strokeWidth="0.9" fill="none">
        <line x1="0" y1="0" x2="12" y2="6" stroke="#ef4444" />
        <line x1="0" y1="0" x2="-10" y2="5" stroke="#22c55e" />
        <line x1="0" y1="0" x2="0" y2="-12" stroke="#38bdf8" />
        <text x="14" y="9" fill="#ef4444" fontSize="4.5" fontFamily="monospace">X</text>
        <text x="-16" y="8" fill="#22c55e" fontSize="4.5" fontFamily="monospace">Y</text>
        <text x="-2" y="-14" fill="#38bdf8" fontSize="4.5" fontFamily="monospace">Z</text>
      </g>

      {/* Pilares Verticais do Volume Frustum (Linhas guia tracejadas) */}
      <g stroke="#334155" strokeWidth="0.8" strokeDasharray="2 3">
        <line x1="54" y1="126" x2="54" y2="46" />
        <line x1="186" y1="126" x2="186" y2="46" />
        <line x1="120" y1="148" x2="120" y2="68" />
        <line x1="120" y1="104" x2="120" y2="24" />
      </g>

      {/* Conduítes e Vetores de Conexão Neural com Pulso Animado */}
      <g strokeWidth="1.2">
        {/* Conexões Verticais Principais */}
        <line
          x1="87"
          y1="126"
          x2="87"
          y2="46"
          stroke="url(#synapseGrad)"
          className="iso-tensor-flow"
        />
        <line
          x1="120"
          y1="115"
          x2="120"
          y2="35"
          stroke="url(#synapseGrad)"
          className="iso-tensor-flow"
        />
        <line
          x1="120"
          y1="137"
          x2="120"
          y2="57"
          stroke="url(#synapseGrad)"
          className="iso-tensor-flow"
        />
        <line
          x1="153"
          y1="126"
          x2="153"
          y2="46"
          stroke="url(#synapseGrad)"
          className="iso-tensor-flow"
        />

        {/* Vetores Cruzados de Atenção Multi-Head (Attention Diagonals) */}
        <line
          x1="87"
          y1="126"
          x2="120"
          y2="75"
          stroke="#38bdf8"
          strokeWidth="0.9"
          strokeOpacity="0.75"
          className="iso-tensor-flow"
        />
        <line
          x1="120"
          y1="115"
          x2="153"
          y2="86"
          stroke="#38bdf8"
          strokeWidth="0.9"
          strokeOpacity="0.75"
          className="iso-tensor-flow"
        />
        <line
          x1="87"
          y1="86"
          x2="120"
          y2="57"
          stroke="#fbbf24"
          strokeWidth="0.9"
          strokeOpacity="0.75"
          className="iso-tensor-flow"
        />
        <line
          x1="120"
          y1="97"
          x2="153"
          y2="46"
          stroke="#fbbf24"
          strokeWidth="0.9"
          strokeOpacity="0.75"
          className="iso-tensor-flow"
        />
      </g>

      {/* As 3 Camadas Isométricas (Planos de tensores) */}
      {layers.map((layer, idx) => {
        const { y, label, color, stroke } = layer;
        return (
          <g key={`tensor-layer-${idx}`}>
            {/* Superfície do Plano */}
            <polygon
              points={`120,${y - 22} 186,${y} 120,${y + 22} 54,${y}`}
              fill="url(#planeBgGrad)"
              stroke={stroke}
              strokeWidth="1.2"
            />

            {/* Linhas de Grade Interna 4x4 do Tensor */}
            <g stroke={stroke} strokeWidth="0.6" strokeOpacity="0.35" fill="none">
              <line x1="70.5" y1={y - 5.5} x2="136.5" y2={y + 16.5} />
              <line x1="87" y1={y - 11} x2="153" y2={y + 11} />
              <line x1="103.5" y1={y - 16.5} x2="169.5" y2={y + 5.5} />

              <line x1="70.5" y1={y + 5.5} x2="136.5" y2={y - 16.5} />
              <line x1="87" y1={y + 11} x2="153" y2={y - 11} />
              <line x1="103.5" y1={y + 16.5} x2="169.5" y2={y - 5.5} />
            </g>

            {/* Rótulo da Camada */}
            <text
              x="50"
              y={y + 6}
              textAnchor="end"
              fill={color}
              fontSize="5"
              fontFamily="monospace"
              fontWeight="bold"
            >
              {label}
            </text>

            {/* Nós de Processamento Neurais (Vértices com brilho ativo) */}
            {[
              { cx: 87, cy: y },
              { cx: 120, cy: y - 11 },
              { cx: 120, cy: y },
              { cx: 120, cy: y + 11 },
              { cx: 153, cy: y },
            ].map((node, nIdx) => (
              <g key={`node-${idx}-${nIdx}`}>
                <circle
                  cx={node.cx}
                  cy={node.cy}
                  r="3.5"
                  fill="#090d16"
                  stroke={stroke}
                  strokeWidth="0.9"
                />
                <circle
                  cx={node.cx}
                  cy={node.cy}
                  r="1.8"
                  fill={color}
                  className="iso-node-active"
                />
              </g>
            ))}
          </g>
        );
      })}

      {/* Rodapé de Status do Benchmark */}
      <text
        x="218"
        y="164"
        textAnchor="end"
        fill="#10b981"
        fontSize="5.5"
        fontFamily="monospace"
        fontWeight="bold"
      >
        EVAL: 100% · PASS
      </text>
    </svg>
  );
}

/**
 * TerminalStack (variant="terminal" para Prompts):
 * Disquete industrial 3.5" HD (1.44MB) clássico dos anos 90 em projeção isométrica.
 * Chassi plástico com chanfro de inserção 45°, obturador metálico de alumínio escovado
 * com janela oval de leitura/gravação, trava de proteção contra gravação, orifício HD,
 * etiqueta datilografada autêntica (PROMPT_DATA.DAT // DIR: /LIB/) e LED de atividade do drive.
 */
function TerminalStack({ size = "md" }: IsoComponentProps) {
  return (
    <svg
      viewBox="0 0 240 180"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={cn(
        "w-full h-auto select-none transition-transform duration-300 drop-shadow-md group-hover:scale-105",
        sizeClasses[size]
      )}
      aria-hidden="true"
    >
      <defs>
        {/* Plástico escuro industrial do disquete */}
        <linearGradient id="floppyPlastic" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#2c2e33" />
          <stop offset="50%" stopColor="#212226" />
          <stop offset="100%" stopColor="#161719" />
        </linearGradient>

        {/* Obturador de alumínio escovado */}
        <linearGradient id="floppyShutter" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#cbd5e1" />
          <stop offset="35%" stopColor="#f8fafc" />
          <stop offset="70%" stopColor="#94a3b8" />
          <stop offset="100%" stopColor="#64748b" />
        </linearGradient>

        {/* Papel da etiqueta adesiva */}
        <linearGradient id="floppyLabel" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="100%" stopColor="#f1f5f9" />
        </linearGradient>

        {/* Sombra de projeção */}
        <filter id="floppyShadow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="5" />
        </filter>
      </defs>

      {/* Sombra projetada na mesa/drive */}
      <polygon
        points="120,62 196,102 120,144 44,102"
        fill="rgba(0,0,0,0.38)"
        filter="url(#floppyShadow)"
      />

      {/* Chassi do Disquete 3.5" - Extrusão Lateral Esquerda (Espessura 8px) */}
      <polygon
        points="54,94 120,130 120,138 54,102"
        fill="#121315"
        stroke="#090a0b"
        strokeWidth="0.8"
      />

      {/* Chassi do Disquete 3.5" - Extrusão Lateral Direita */}
      <polygon
        points="120,130 186,94 186,102 120,138"
        fill="#1e2024"
        stroke="#121315"
        strokeWidth="0.8"
      />

      {/* Chassi do Disquete 3.5" - Face Superior (com chanfro de inserção 45° no canto superior direito) */}
      <polygon
        points="120,130 54,94 116,56 166,81 180,89 186,94"
        fill="url(#floppyPlastic)"
        stroke="#383a42"
        strokeWidth="1"
      />

      {/* Ranhuras de Aderência para Dedos (Molded Finger Grip) */}
      <g stroke="#141517" strokeWidth="0.9">
        <line x1="88" y1="67" x2="108" y2="57" />
        <line x1="91" y1="69" x2="111" y2="59" />
        <line x1="94" y1="71" x2="114" y2="61" />
        <line x1="97" y1="73" x2="117" y2="63" />
      </g>

      {/* Trava de Proteção Contra Gravação (Write-Protect Notch - Canto Inferior Esquerdo) */}
      <g transform="translate(64, 102)">
        <polygon
          points="-4,-2 4,2 2,4 -6,0"
          fill="#09090b"
          stroke="#383a42"
          strokeWidth="0.5"
        />
        {/* Slider Vermelho da Trava */}
        <rect
          x="-3"
          y="-1"
          width="3.5"
          height="3"
          fill="#ef4444"
          rx="0.5"
        />
      </g>

      {/* Orifício de Detecção HD (High-Density 1.44MB - Canto Inferior Direito) */}
      <g transform="translate(176, 102)">
        <polygon
          points="-4,-2 4,2 2,4 -6,0"
          fill="#09090b"
          stroke="#383a42"
          strokeWidth="0.5"
        />
      </g>
      {/* Logotipo "HD" em Baixo Relevo */}
      <text
        x="166"
        y="94"
        fill="#52525b"
        fontSize="6.5"
        fontWeight="bold"
        fontFamily="monospace"
      >
        HD
      </text>

      {/* Obturador Metálico de Alumínio (Shutter) */}
      <polygon
        points="82,72 144,72 154,78 154,86 92,86 82,80"
        fill="url(#floppyShutter)"
        stroke="#64748b"
        strokeWidth="0.8"
      />

      {/* Seta Gravada no Metal (Direção de Inserção no Drive) */}
      <polygon
        points="120,68 116,72 124,72"
        fill="#475569"
      />

      {/* Abertura do Cabeçote de Leitura/Gravação no Obturador */}
      <polygon
        points="112,74 126,81 123,87 109,80"
        fill="#09090b"
      />
      {/* Superfície Magnética de Óxido de Ferro Visível sob o Obturador */}
      <ellipse
        cx="118"
        cy="80.5"
        rx="8"
        ry="4"
        fill="#1c1917"
        stroke="#44403c"
        strokeWidth="0.5"
      />

      {/* Etiqueta Adesiva de Papel Datilografada dos Anos 90 */}
      <polygon
        points="76,96 158,96 120,123 68,105"
        fill="url(#floppyLabel)"
        stroke="#cbd5e1"
        strokeWidth="0.8"
      />

      {/* Faixas Horizontais Coloridas da Etiqueta (Estilo 3M / Maxell / Sony anos 90) */}
      {/* Faixa Âmbar */}
      <polygon
        points="76,96 158,96 156,98.5 78,98.5"
        fill="#f59e0b"
      />
      {/* Faixa Ciano */}
      <polygon
        points="78,99.5 156,99.5 154,101.5 80,101.5"
        fill="#0284c7"
      />

      {/* Texto Datilografado da Etiqueta em Perspectiva Isométrica */}
      <g transform="matrix(0.7071, 0.3536, -0.7071, 0.3536, 118, 109)">
        <text
          x="0"
          y="-6"
          textAnchor="middle"
          fill="#0f172a"
          fontFamily="monospace"
          fontSize="6.5"
          fontWeight="bold"
          letterSpacing="0.06em"
        >
          PROMPT_DATA.DAT
        </text>
        <text
          x="0"
          y="0"
          textAnchor="middle"
          fill="#334155"
          fontFamily="monospace"
          fontSize="5"
          letterSpacing="0.04em"
        >
          DIR: /LIB/PROMPTS/
        </text>
        <text
          x="0"
          y="6"
          textAnchor="middle"
          fill="#475569"
          fontFamily="monospace"
          fontSize="4.2"
          letterSpacing="0.04em"
        >
          2HD · 1.44MB · VER 1.996
        </text>
        <text
          x="0"
          y="12"
          textAnchor="middle"
          fill="#047857"
          fontFamily="monospace"
          fontSize="4"
          fontWeight="bold"
          letterSpacing="0.04em"
        >
          [READ/WRITE: OK]
        </text>
      </g>

      {/* LED Indicador de Leitura do Drive Floppy (Drive Bay Activity) */}
      <g transform="translate(186, 118)">
        <circle cx="0" cy="0" r="2.2" fill="#16a34a" />
        <circle
          cx="0"
          cy="0"
          r="5"
          fill="#4ade80"
          opacity="0.5"
          className="iso-bus-led"
        />
        <text
          x="-2"
          y="10"
          textAnchor="end"
          fill="#64748b"
          fontSize="5"
          fontFamily="monospace"
        >
          FDD A: 1.44MB
        </text>
      </g>
    </svg>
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
      {variant === "chip" && <ChipLayers size={size} />}
      {variant === "brain" && <BrainLayers size={size} />}
      {variant === "terminal" && <TerminalStack size={size} />}
    </div>
  );
}

/**
 * Fallback de compatibilidade retroativa para páginas que eventualmente
 * referenciem InteractiveSoc.
 */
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
      <ChipLayers size="lg" />
    </div>
  );
}

