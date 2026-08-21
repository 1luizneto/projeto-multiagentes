import {
  PromptItem,
  CreatePromptDTO,
  UpdatePromptDTO,
  PromptFilter,
} from "@/types/prompt";
import { fetchAPI } from "@/lib/api";

class PromptService {
  async getPrompts(filter?: PromptFilter): Promise<PromptItem[]> {
    try {
      const data = await fetchAPI("/benchmarks/prompts/", {
        method: "GET",
      });

      if (Array.isArray(data)) {
        let backendPrompts = data;

        // Aplicação de filtros no client-side
        if (filter) {
          if (filter.search) {
            const term = filter.search.toLowerCase();
            backendPrompts = backendPrompts.filter(
              (p) =>
                p.label.toLowerCase().includes(term) ||
                p.text.toLowerCase().includes(term) ||
                (p.expected_response && p.expected_response.toLowerCase().includes(term))
            );
          }
          if (filter.type && filter.type !== "ALL") {
            backendPrompts = backendPrompts.filter((p) => p.type === filter.type);
          }
          if (filter.is_active !== undefined && filter.is_active !== "ALL") {
            backendPrompts = backendPrompts.filter((p) => p.is_active === filter.is_active);
          }
        }
        return backendPrompts;
      }
      return [];
    } catch (error) {
      console.error("Erro ao buscar prompts do backend:", error);
      throw new Error("Não foi possível carregar os prompts.");
    }
  }

  async createPrompt(dto: CreatePromptDTO): Promise<PromptItem> {
    if (!dto.text || !dto.text.trim()) {
      throw new Error("O conteúdo do prompt não pode estar vazio.");
    }
    if (dto.text.length > 5000) {
      throw new Error("O prompt excede o limite máximo de 5000 caracteres.");
    }
    if (!dto.label || !dto.label.trim()) {
      throw new Error("O rótulo (label) do prompt é obrigatório.");
    }

    // Construindo o payload estritamente alinhado com o schema OpenAPI
    const newPromptPayload = {
      label: dto.label.trim(),
      text: dto.text.trim(),
      expected_response: dto.expected_response?.trim() || null,
      is_active: dto.is_active ?? true,
      type: dto.type || "TEXT",
      image_base64: dto.type === "MULTIMODAL" ? dto.image_base64 || undefined : undefined,
      image_format: dto.type === "MULTIMODAL" ? dto.image_format || "PNG" : undefined,
      can_be_skipped: dto.can_be_skipped ?? false,
    };

    try {
      const data = await fetchAPI("/benchmarks/prompts/", {
        method: "POST",
        body: JSON.stringify(newPromptPayload),
      });
      return data;
    } catch (error) {
      console.error("Erro ao criar prompt:", error);
      throw new Error("Falha ao criar prompt. Verifique os dados e tente novamente.");
    }
  }

  async updatePrompt(id: string, dto: UpdatePromptDTO): Promise<PromptItem> {
    if (dto.text !== undefined) {
      if (!dto.text.trim()) throw new Error("O conteúdo do prompt não pode estar vazio.");
      if (dto.text.length > 5000) throw new Error("O prompt excede o limite máximo de 5000 caracteres.");
    }

    try {
      const data = await fetchAPI(`/benchmarks/prompts/${id}/`, {
        method: "PATCH",
        body: JSON.stringify(dto),
      });
      return data;
    } catch (error) {
      console.error(`Erro ao atualizar o prompt ${id}:`, error);
      throw new Error("Falha ao atualizar o prompt.");
    }
  }

  async deletePrompt(id: string): Promise<void> {
    try {
      await fetchAPI(`/benchmarks/prompts/${id}/`, {
        method: "DELETE",
      });
    } catch (error) {
      console.error(`Erro ao deletar o prompt ${id}:`, error);
      throw new Error("Falha ao deletar o prompt.");
    }
  }

  async duplicatePrompt(id: string): Promise<PromptItem> {
    const current = await this.getPrompts();
    const target = current.find((p) => p.id === id);
    if (!target) throw new Error("Prompt original não encontrado.");

    const dto: CreatePromptDTO = {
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
