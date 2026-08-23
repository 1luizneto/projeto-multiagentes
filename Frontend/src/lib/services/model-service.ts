import { fetchAPI } from "@/lib/api";

const BASE_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1";

// Item do catálogo público (GET /benchmarks/modelos/buscar/?q=)
export interface CatalogModel {
  name: string;
  description: string;
  sizes: string[];
  capabilities: string[];
  install_ref: string;
  is_installed: boolean;
  installed_id: string | null;
}

// Modelo instalado localmente (GET /benchmarks/modelos/)
export interface InstalledModel {
  id: string;
  name: string;
  tag: string;
  size: string;
  is_downloaded: boolean;
  model_type: string;
  description: string;
  capabilities: string[];
  catalog_sizes: string[];
}

// Metadados do catálogo salvos ao instalar.
export interface CatalogMeta {
  description?: string;
  capabilities?: string[];
  sizes?: string[];
}

class ModelService {
  async search(query: string): Promise<CatalogModel[]> {
    const data = await fetchAPI(
      `/benchmarks/modelos/buscar/?q=${encodeURIComponent(query)}`,
      { method: "GET" }
    );
    return Array.isArray(data) ? data : [];
  }

  async getInstalled(): Promise<InstalledModel[]> {
    const data = await fetchAPI("/benchmarks/modelos/", { method: "GET" });
    return Array.isArray(data) ? data : [];
  }

  async remove(id: string): Promise<void> {
    await fetchAPI(`/benchmarks/modelos/${id}/remover/`, { method: "POST" });
  }

  // Instala via o endpoint existente /baixar/, que faz stream NDJSON de
  // progresso. Lê o stream até o fim; chama onProgress a cada linha (opcional).
  async install(
    name: string,
    catalog?: CatalogMeta,
    onProgress?: (chunk: Record<string, unknown>) => void
  ): Promise<void> {
    const token =
      typeof window !== "undefined"
        ? localStorage.getItem("access_token")
        : null;
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      "ngrok-skip-browser-warning": "true",
    };
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const response = await fetch(`${BASE_URL}/benchmarks/modelos/baixar/`, {
      method: "POST",
      headers,
      body: JSON.stringify({
        name,
        description: catalog?.description,
        capabilities: catalog?.capabilities,
        sizes: catalog?.sizes,
      }),
    });
    if (!response.ok || !response.body) {
      throw new Error(`Falha ao instalar o modelo (${response.status}).`);
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let lastError: string | null = null;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) {
        if (!line.trim()) continue;
        try {
          const chunk = JSON.parse(line);
          if (chunk.error) lastError = chunk.error;
          onProgress?.(chunk);
        } catch {
          /* ignora linhas parciais/não-JSON */
        }
      }
    }
    if (lastError) throw new Error(lastError);
  }
}

export const modelService = new ModelService();
