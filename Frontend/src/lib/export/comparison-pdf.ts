import { jsPDF } from "jspdf";
import autoTable from "jspdf-autotable";

// Verde do "melhor resultado" (green-600). Sem ícones/emojis no PDF.
const GREEN: [number, number, number] = [22, 163, 74];

type Favorable = "a" | "b" | null | undefined;
type MetricPair = { a: number | null; b: number | null; favorable?: Favorable };

// Subconjunto do ComparePayload da tela Comparar usado na exportação.
export interface ComparisonData {
  benchmark_a: { name: string };
  benchmark_b: { name: string };
  metrics: {
    performance: {
      has_sufficient_warm_samples: { a: boolean; b: boolean };
      latency_seconds_mean: MetricPair;
      latency_seconds_p95: MetricPair;
      throughput_tps_mean: MetricPair;
      success_rate: MetricPair;
      sample_size: { a: number; b: number };
    };
    resources: {
      available_a: boolean;
      available_b: boolean;
      peak_ram_mb: MetricPair;
      avg_cpu_percent: MetricPair;
      avg_cpu_freq_mhz: MetricPair;
      avg_temperature_celsius: MetricPair;
      throttling_suspected: { a: boolean; b: boolean };
    };
    quality: {
      available_a: boolean;
      available_b: boolean;
      avg_score: MetricPair;
    };
    disk: { models: { model_name: string; a: number | null; b: number | null }[] };
  };
  config_diff: {
    models: { common: string[]; only_a: string[]; only_b: string[] };
    hardware_profiles: { common: string[]; only_a: string[]; only_b: string[] };
  };
}

// "<modelos> em <perfis>" para um lado (A/B), reconstruído do config_diff.
function describeSide(data: ComparisonData, side: "a" | "b"): string {
  const pick = <T,>(o: { common: T[]; only_a: T[]; only_b: T[] }) =>
    [...o.common, ...(side === "a" ? o.only_a : o.only_b)];
  const models = pick(data.config_diff.models).join(", ") || "—";
  const profiles = pick(data.config_diff.hardware_profiles).join(", ") || "—";
  return `${models} em ${profiles}`;
}

// Uma linha da matriz: rótulo + valores formatados + lado favorável.
interface Row {
  label: string;
  a: string;
  b: string;
  favorable?: Favorable;
}

function fmt(v: number | null | undefined, digits = 1, unit = ""): string {
  if (v === null || v === undefined) return "—";
  return `${v.toFixed(digits)}${unit ? ` ${unit}` : ""}`;
}

function formatBytes(bytes: number | null): string {
  if (bytes === null || bytes === undefined) return "—";
  return `${(bytes / 1e6).toFixed(0)} MB`;
}

const yesNo = (v: boolean) => (v ? "Sim" : "Não");

function metricRow(
  label: string,
  pair: MetricPair,
  digits: number,
  unit: string,
  available = true
): Row {
  if (!available) return { label, a: "indisponível", b: "indisponível" };
  return {
    label,
    a: fmt(pair.a, digits, unit),
    b: fmt(pair.b, digits, unit),
    favorable: pair.favorable,
  };
}

function buildSections(data: ComparisonData): { title: string; rows: Row[] }[] {
  const p = data.metrics.performance;
  const r = data.metrics.resources;
  const q = data.metrics.quality;
  const resAvail = r.available_a && r.available_b;
  const qAvail = q.available_a && q.available_b;

  const sections: { title: string; rows: Row[] }[] = [
    {
      title: "Desempenho",
      rows: [
        metricRow("Latência média", p.latency_seconds_mean, 2, "s"),
        metricRow("Latência p95", p.latency_seconds_p95, 2, "s"),
        metricRow("Throughput médio", p.throughput_tps_mean, 1, "tok/s"),
        metricRow("Taxa de sucesso", p.success_rate, 0, "%"),
        { label: "Amostra (n)", a: String(p.sample_size.a), b: String(p.sample_size.b) },
        {
          label: "Amostra warm insuficiente",
          a: yesNo(!p.has_sufficient_warm_samples.a),
          b: yesNo(!p.has_sufficient_warm_samples.b),
        },
      ],
    },
    {
      title: "Consumo de Recursos",
      rows: [
        metricRow("RAM pico", r.peak_ram_mb, 0, "MB", resAvail),
        metricRow("CPU% médio", r.avg_cpu_percent, 0, "%", resAvail),
        metricRow("Clock médio", r.avg_cpu_freq_mhz, 0, "MHz", resAvail),
        metricRow("Temperatura média", r.avg_temperature_celsius, 0, "°C", resAvail),
        {
          label: "Throttling suspeito",
          a: yesNo(r.throttling_suspected.a),
          b: yesNo(r.throttling_suspected.b),
        },
      ],
    },
    {
      title: "Qualidade",
      rows: [
        qAvail
          ? {
              label: "Nota média (Judge)",
              a: fmt(q.avg_score.a != null ? q.avg_score.a * 100 : null, 0, "%"),
              b: fmt(q.avg_score.b != null ? q.avg_score.b * 100 : null, 0, "%"),
              favorable: q.avg_score.favorable,
            }
          : { label: "Nota média (Judge)", a: "indisponível", b: "indisponível" },
      ],
    },
  ];

  if (data.metrics.disk.models.length > 0) {
    sections.push({
      title: "Tamanho em Disco por Modelo",
      rows: data.metrics.disk.models.map((m) => ({
        label: m.model_name,
        a: formatBytes(m.a),
        b: formatBytes(m.b),
      })),
    });
  }

  return sections;
}

function slugify(s: string): string {
  return s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-zA-Z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .toLowerCase();
}

/** Gera o PDF da matriz comparativa e dispara o download. */
export function exportComparisonPdf(data: ComparisonData): void {
  const doc = new jsPDF({ unit: "pt", format: "a4" });
  const nameA = data.benchmark_a.name;
  const nameB = data.benchmark_b.name;

  doc.setFont("helvetica", "bold");
  doc.setFontSize(16);
  doc.text("Comparação de Benchmarks", 40, 48);
  doc.setFont("helvetica", "normal");
  doc.setFontSize(10);
  doc.text(`A: ${nameA} (${describeSide(data, "a")})`, 40, 66);
  doc.text(`B: ${nameB} (${describeSide(data, "b")})`, 40, 82);

  let cursorY = 100;
  const firstColLabel = "Métrica";

  for (const section of buildSections(data)) {
    const isDisk = section.title === "Tamanho em Disco por Modelo";
    const header = isDisk ? "Modelo" : firstColLabel;

    doc.setFont("helvetica", "bold");
    doc.setFontSize(11);
    doc.text(section.title, 40, cursorY);
    cursorY += 6;

    autoTable(doc, {
      startY: cursorY,
      head: [[header, `A · ${nameA}`, `B · ${nameB}`]],
      body: section.rows.map((r) => [r.label, r.a, r.b]),
      styles: { font: "helvetica", fontSize: 9, cellPadding: 5 },
      headStyles: { fillColor: [30, 30, 30], textColor: [255, 255, 255] },
      columnStyles: { 0: { cellWidth: 200 } },
      margin: { left: 40, right: 40 },
      // Melhor resultado em verde (fonte), sem ícones — só onde há favorable.
      didParseCell: (hook) => {
        if (hook.section !== "body") return;
        const fav = section.rows[hook.row.index]?.favorable;
        if (
          (fav === "a" && hook.column.index === 1) ||
          (fav === "b" && hook.column.index === 2)
        ) {
          hook.cell.styles.textColor = GREEN;
          hook.cell.styles.fontStyle = "bold";
        }
      },
    });

    // finalY do plugin autotable para posicionar a próxima seção.
    const finalY = (doc as unknown as { lastAutoTable: { finalY: number } })
      .lastAutoTable.finalY;
    cursorY = finalY + 24;
  }

  doc.save(`comparacao-${slugify(nameA)}-vs-${slugify(nameB)}.pdf`);
}
