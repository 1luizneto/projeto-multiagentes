// Tipo unificado de modelo/prompt, alinhado aos tipos de prompt do backend:
// "TEXT" (Textual) e "MULTIMODAL" (Multimodal).
export type TypeKind = "TEXT" | "MULTIMODAL";

// Resolve o tipo de um MODELO a partir do model_type do backend + capabilities
// reais da variante. Vira binário Textual/Multimodal (igual aos prompts).
export function modelKind(modelType: string, capabilities: string[]): TypeKind {
  const caps = capabilities.map((c) => c.toLowerCase());
  const multimodal =
    modelType === "MULTIMODAL" ||
    modelType === "VISION_LANGUAGE" ||
    caps.some((c) =>
      ["vision", "image", "video", "audio", "clip", "mllama", "llava"].some((k) => c.includes(k))
    );
  return multimodal ? "MULTIMODAL" : "TEXT";
}

// Rótulo de exibição padrão em todos os locais.
export function kindLabel(kind: string): string {
  return kind === "MULTIMODAL" ? "Multimodal" : "Textual";
}

// Cores dentro da paleta do layout, próximas ao marrom, diferenciando os dois:
// Textual = marrom-dourado (âmbar); Multimodal = marrom-avermelhado (laranja/rust).
export function kindColorClass(kind: string): string {
  return kind === "MULTIMODAL"
    ? "text-orange-800 dark:text-orange-400 border-orange-800/40"
    : "text-amber-700 dark:text-amber-500 border-amber-700/40";
}
