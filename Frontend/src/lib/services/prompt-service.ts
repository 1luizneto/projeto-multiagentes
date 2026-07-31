import {
  PromptItem,
  CreatePromptDTO,
  UpdatePromptDTO,
  PromptFilter,
} from "@/types/prompt";

const LOCAL_STORAGE_KEY = "edge_llm_prompts_db_v1";

// Dados iniciais padrão (Mocks baseados na suite de testes do projeto)
const DEFAULT_INITIAL_PROMPTS: PromptItem[] = [
  {
    id: "f83a1210-9b48-4e0d-83b6-98124501a110",
    benchmark_config: "default-benchmark-1",
    label: "Sumarização de Texto Curto",
    text: "Resuma o seguinte artigo científico sobre Edge Computing em até 3 frases destacando os pontos principais: {{texto}}",
    expected_response: "Artigo aborda a diminuição de latência e consumo energético em nós de borda utilizando SLMs.",
    is_active: true,
    type: "TEXT",
    created_at: new Date(Date.now() - 86400000 * 2).toISOString(),
    updated_at: new Date(Date.now() - 86400000 * 2).toISOString(),
  },
  {
    id: "a12b34cd-56ef-7890-ab12-3456789012cd",
    benchmark_config: "default-benchmark-1",
    label: "Raciocínio Lógico Matemático",
    text: "Um nó edge possui 4 vCPUs e opera com 85% de utilização. Se um contêiner Docker do Ollama consome 2.5 vCPUs, qual o percentual restante de vCPU ociosa?",
    expected_response: "Uso atual: 3.4 vCPUs. Restam 0.6 vCPUs (15% da capacidade total do sistema).",
    is_active: true,
    type: "TEXT",
    created_at: new Date(Date.now() - 86400000 * 1).toISOString(),
    updated_at: new Date(Date.now() - 86400000 * 1).toISOString(),
  },
  {
    id: "c98d76ef-54ab-3210-fe98-76543210fe98",
    benchmark_config: "default-benchmark-1",
    label: "Análise de Diagrama de Arquitetura",
    text: "Examine a imagem fornecida da arquitetura de hardware edge e identifique o gargalo de memória RAM.",
    expected_response: "A alocação da GPU integrada compartilha a RAM do sistema (Unified Memory), causando contenção no modelo Phi-3.",
    is_active: true,
    type: "MULTIMODAL",
    image_base64:
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==",
    image_format: "PNG",
    can_be_skipped: false,
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
  },
];

class PromptService {
  private getLocalPrompts(): PromptItem[] {
    if (typeof window === "undefined") return DEFAULT_INITIAL_PROMPTS;
    try {
      const saved = localStorage.getItem(LOCAL_STORAGE_KEY);
      if (!saved) {
        localStorage.setItem(LOCAL_STORAGE_KEY, JSON.stringify(DEFAULT_INITIAL_PROMPTS));
        return DEFAULT_INITIAL_PROMPTS;
      }
      return JSON.parse(saved);
    } catch {
      return DEFAULT_INITIAL_PROMPTS;
    }
  }

  private saveLocalPrompts(prompts: PromptItem[]): void {
    if (typeof window === "undefined") return;
    try {
      localStorage.setItem(LOCAL_STORAGE_KEY, JSON.stringify(prompts));
    } catch (e) {
      console.error("Erro ao salvar prompts no localStorage:", e);
    }
  }

  async getPrompts(filter?: PromptFilter): Promise<PromptItem[]> {
    try {
      // Tentar endpoint backend primeiro se disponível
      const response = await fetch("/api/v1/benchmarks/prompts/", {
        method: "GET",
        headers: { "Content-Type": "application/json" },
      });
      if (response.ok) {
        const data = await response.json();
        if (Array.isArray(data)) return data;
      }
    } catch {
      // Fallback gracioso para local storage em desenvolvimento
    }

    let prompts = this.getLocalPrompts();

    if (filter) {
      if (filter.search) {
        const term = filter.search.toLowerCase();
        prompts = prompts.filter(
          (p) =>
            p.label.toLowerCase().includes(term) ||
            p.text.toLowerCase().includes(term) ||
            (p.expected_response && p.expected_response.toLowerCase().includes(term))
        );
      }

      if (filter.type && filter.type !== "ALL") {
        prompts = prompts.filter((p) => p.type === filter.type);
      }

      if (filter.is_active !== undefined && filter.is_active !== "ALL") {
        prompts = prompts.filter((p) => p.is_active === filter.is_active);
      }
    }

    return prompts;
  }

  async createPrompt(dto: CreatePromptDTO): Promise<PromptItem> {
    // Validações estritas compartilhadas com o backend
    if (!dto.text || !dto.text.trim()) {
      throw new Error("O conteúdo do prompt não pode estar vazio.");
    }
    if (dto.text.length > 5000) {
      throw new Error("O prompt excede o limite máximo de 5000 caracteres.");
    }
    if (!dto.label || !dto.label.trim()) {
      throw new Error("O rótulo (label) do prompt é obrigatório.");
    }

    const newPrompt: PromptItem = {
      id: crypto.randomUUID(),
      benchmark_config: dto.benchmark_config || "default-benchmark-1",
      label: dto.label.trim(),
      text: dto.text.trim(),
      expected_response: dto.expected_response?.trim() || null,
      is_active: dto.is_active ?? true,
      type: dto.type,
      image_base64: dto.type === "MULTIMODAL" ? dto.image_base64 || null : null,
      image_format: dto.type === "MULTIMODAL" ? dto.image_format || "PNG" : null,
      can_be_skipped: dto.can_be_skipped ?? false,
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };

    try {
      const response = await fetch("/api/v1/benchmarks/prompts/", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(newPrompt),
      });
      if (response.ok) {
        return await response.json();
      }
    } catch {
      // Usar armazenamento local se backend offline
    }

    const current = this.getLocalPrompts();
    // Validar unicidade do rótulo
    if (current.some((p) => p.label.toLowerCase() === newPrompt.label.toLowerCase())) {
      throw new Error("Já existe um prompt com este rótulo para a configuração selecionada.");
    }

    const updated = [newPrompt, ...current];
    this.saveLocalPrompts(updated);
    return newPrompt;
  }

  async updatePrompt(id: string, dto: UpdatePromptDTO): Promise<PromptItem> {
    const current = this.getLocalPrompts();
    const index = current.findIndex((p) => p.id === id);
    if (index === -1) {
      throw new Error("Prompt não encontrado.");
    }

    if (dto.text !== undefined) {
      if (!dto.text.trim()) throw new Error("O conteúdo do prompt não pode estar vazio.");
      if (dto.text.length > 5000) throw new Error("O prompt excede o limite máximo de 5000 caracteres.");
    }

    const updatedItem: PromptItem = {
      ...current[index],
      ...dto,
      label: dto.label ? dto.label.trim() : current[index].label,
      text: dto.text ? dto.text.trim() : current[index].text,
      updated_at: new Date().toISOString(),
    };

    try {
      const response = await fetch(`/api/v1/benchmarks/prompts/${id}/`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(updatedItem),
      });
      if (response.ok) {
        return await response.json();
      }
    } catch {
      // Fallback para local storage
    }

    current[index] = updatedItem;
    this.saveLocalPrompts(current);
    return updatedItem;
  }

  async deletePrompt(id: string): Promise<void> {
    try {
      await fetch(`/api/v1/benchmarks/prompts/${id}/`, {
        method: "DELETE",
      });
    } catch {
      // Fallback
    }

    const current = this.getLocalPrompts();
    const filtered = current.filter((p) => p.id !== id);
    this.saveLocalPrompts(filtered);
  }

  async duplicatePrompt(id: string): Promise<PromptItem> {
    const current = this.getLocalPrompts();
    const target = current.find((p) => p.id === id);
    if (!target) throw new Error("Prompt original não encontrado.");

    const dto: CreatePromptDTO = {
      benchmark_config: target.benchmark_config,
      label: `${target.label} (Cópia)`,
      text: target.text,
      expected_response: target.expected_response,
      is_active: target.is_active,
      type: target.type,
      image_base64: target.image_base64,
      image_format: target.image_format,
      can_be_skipped: target.can_be_skipped,
    };

    return this.createPrompt(dto);
  }
}

export const promptService = new PromptService();
