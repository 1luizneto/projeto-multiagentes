export type PromptType = "TEXT" | "MULTIMODAL";

export type ImageFormat = "PNG" | "JPG" | "JPEG" | "GIF" | "WEBP";

export interface PromptItem {
  id: string;
  benchmark_config?: string | null;
  label: string;
  text: string;
  expected_response?: string | null;
  is_active: boolean;
  type: PromptType;

  // Campos Multimodais (apenas se type === "MULTIMODAL")
  image_base64?: string | null;
  image_format?: ImageFormat | null;
  can_be_skipped?: boolean;
  skip_reason?: string | null;

  // Metadados
  created_at?: string;
  updated_at?: string;
}

// ✅ NOVA INTERFACE: Exclusiva para o payload de criação do Benchmark
export interface BenchmarkPromptPayload {
  id?: string;
  label: string;
  text: string;
  type: PromptType;
  expected_response?: string | null;
}

export interface CreatePromptDTO {
  benchmark_config?: string | null;
  label: string;
  text: string;
  expected_response?: string | null;
  is_active?: boolean;
  type: PromptType;
  image_base64?: string | null;
  image_format?: ImageFormat | null;
  can_be_skipped?: boolean;
}

export type UpdatePromptDTO = Partial<CreatePromptDTO>;

export interface PromptFilter {
  search?: string;
  type?: PromptType | "ALL";
  is_active?: boolean | "ALL";
  benchmark_config?: string | "ALL";
}
