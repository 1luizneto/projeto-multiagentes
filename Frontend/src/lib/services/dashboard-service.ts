import { fetchAPI } from "@/lib/api";

export interface DashboardMetrics {
  downloadedModels: number;
  totalModels: number;
  completedBenchmarks: number;
  totalBenchmarks: number;
  hardwareProfilesCount: number;
  totalTokensProcessed: number;
  formattedTokens: string; // Ex: "0", "1.2k", "14.5k", "2.1M"
  averageTps: number | null; // Tokens por segundo médio (ou null se sem dados)
  averageTtft: number | null; // TTFT médio em segundos (ou null)
  peakRamGb: number | null; // RAM de pico em GB (ou null)
  isLoading: boolean;
  error: string | null;
}

interface RawModel {
  id?: string;
  name?: string;
  is_downloaded?: boolean;
}

interface RawBenchmark {
  id?: string;
  status?: string;
}

interface RawHardwareProfile {
  id?: number | string;
  name?: string;
}

interface RawExecution {
  id?: string;
  status?: string;
  generated_tokens?: number | null;
  response_time?: number | null;
  metrics?: Record<string, unknown> | null;
  peak_ram_mb?: number | null;
}

function extractArray<T>(data: unknown): T[] {
  if (Array.isArray(data)) return data;
  if (
    data &&
    typeof data === "object" &&
    "results" in data &&
    Array.isArray((data as { results: unknown }).results)
  ) {
    return (data as { results: T[] }).results;
  }
  return [];
}

export function formatTokens(tokens: number): string {
  if (!Number.isFinite(tokens) || tokens <= 0) {
    return "0";
  }
  if (tokens < 1000) {
    return Math.floor(tokens).toString();
  }
  if (tokens < 1_000_000) {
    return `${(tokens / 1000).toFixed(1)}k`;
  }
  return `${(tokens / 1_000_000).toFixed(1)}M`;
}

function extractRamGb(exec: RawExecution): number | null {
  const checkNum = (val: unknown): number | null => {
    if (typeof val === "number" && Number.isFinite(val) && val > 0) return val;
    if (typeof val === "string") {
      const parsed = parseFloat(val);
      if (Number.isFinite(parsed) && parsed > 0) return parsed;
    }
    return null;
  };

  const peakMb = checkNum(exec.peak_ram_mb);
  if (peakMb !== null) return peakMb / 1024;

  const metrics = exec.metrics;
  if (!metrics || typeof metrics !== "object") return null;
  const m = metrics as Record<string, unknown>;

  const peak = checkNum(m.ram_peak_gb);
  if (peak !== null) return peak;

  const ram = checkNum(m.ram_gb);
  if (ram !== null) return ram;

  const memMb = checkNum(m.memory_mb);
  if (memMb !== null) return memMb / 1024;

  const mPeakMb = checkNum(m.peak_ram_mb);
  if (mPeakMb !== null) return mPeakMb / 1024;

  return null;
}

export class DashboardService {
  getDefaultMetrics(): DashboardMetrics {
    return {
      downloadedModels: 0,
      totalModels: 0,
      completedBenchmarks: 0,
      totalBenchmarks: 0,
      hardwareProfilesCount: 0,
      totalTokensProcessed: 0,
      formattedTokens: "0",
      averageTps: null,
      averageTtft: null,
      peakRamGb: null,
      isLoading: false,
      error: null,
    };
  }

  async getMetrics(): Promise<DashboardMetrics> {
    const results = await Promise.allSettled([
      fetchAPI("/benchmarks/modelos/"),
      fetchAPI("/benchmarks/benchmarks/"),
      fetchAPI("/hardware-profiles/"),
      fetchAPI("/benchmarks/execucoes/"),
    ]);

    const [modelsRes, benchmarksRes, hwRes, execRes] = results;

    const allRejected = results.every((r) => r.status === "rejected");
    let error: string | null = null;
    if (allRejected) {
      error = "Não foi possível conectar ao servidor para obter métricas.";
    }

    // 1. Modelos
    const models =
      modelsRes.status === "fulfilled"
        ? extractArray<RawModel>(modelsRes.value)
        : [];
    const totalModels = models.length;
    const downloadedModels = models.filter(
      (m) => m && m.is_downloaded === true
    ).length;

    // 2. Benchmarks
    const benchmarks =
      benchmarksRes.status === "fulfilled"
        ? extractArray<RawBenchmark>(benchmarksRes.value)
        : [];
    const totalBenchmarks = benchmarks.length;
    const completedBenchmarks = benchmarks.filter(
      (b) => b && b.status?.toUpperCase() === "COMPLETED"
    ).length;

    // 3. Hardware Profiles
    const hardwareProfiles =
      hwRes.status === "fulfilled"
        ? extractArray<RawHardwareProfile>(hwRes.value)
        : [];
    const hardwareProfilesCount = hardwareProfiles.length;

    // 4. Execuções
    const executions =
      execRes.status === "fulfilled"
        ? extractArray<RawExecution>(execRes.value)
        : [];

    let totalTokensProcessed = 0;
    for (const exec of executions) {
      if (
        typeof exec.generated_tokens === "number" &&
        Number.isFinite(exec.generated_tokens) &&
        exec.generated_tokens > 0
      ) {
        totalTokensProcessed += exec.generated_tokens;
      }
    }

    const formattedTokens = formatTokens(totalTokensProcessed);

    // TPS Médio: filtrar execuções onde generated_tokens > 0 e response_time > 0
    const validTpsExecs = executions.filter(
      (e) =>
        typeof e.generated_tokens === "number" &&
        e.generated_tokens > 0 &&
        typeof e.response_time === "number" &&
        e.response_time > 0
    );

    const averageTps =
      validTpsExecs.length > 0
        ? Number(
            (
              validTpsExecs.reduce(
                (acc, e) => acc + e.generated_tokens! / e.response_time!,
                0
              ) / validTpsExecs.length
            ).toFixed(1)
          )
        : null;

    // TTFT Médio: filtrar execuções com response_time > 0
    const validTtftExecs = executions.filter(
      (e) =>
        typeof e.response_time === "number" &&
        Number.isFinite(e.response_time) &&
        e.response_time > 0
    );

    const averageTtft =
      validTtftExecs.length > 0
        ? Number(
            (
              validTtftExecs.reduce((acc, e) => acc + e.response_time!, 0) /
              validTtftExecs.length
            ).toFixed(2)
          )
        : null;

    // Peak RAM em GB
    let maxRam: number | null = null;
    for (const exec of executions) {
      const ram = extractRamGb(exec);
      if (ram !== null) {
        if (maxRam === null || ram > maxRam) {
          maxRam = ram;
        }
      }
    }

    const peakRamGb = maxRam !== null ? Number(maxRam.toFixed(1)) : null;

    return {
      downloadedModels,
      totalModels,
      completedBenchmarks,
      totalBenchmarks,
      hardwareProfilesCount,
      totalTokensProcessed,
      formattedTokens,
      averageTps,
      averageTtft,
      peakRamGb,
      isLoading: false,
      error,
    };
  }
}

export const dashboardService = new DashboardService();
