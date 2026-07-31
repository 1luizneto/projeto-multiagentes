import { ImageFormat } from "@/types/prompt";

export interface ImageValidationResult {
  valid: boolean;
  error?: string;
  base64?: string;
  format?: ImageFormat;
  sizeBytes?: number;
  width?: number;
  height?: number;
}

const MAX_SIZE_BYTES = 10 * 1024 * 1024; // 10MB limit (matching Backend rules)
const MAX_DIMENSION = 4096; // 4096px limit (matching Backend rules)

/**
 * Converte um arquivo de imagem para Base64 e executa as validações do backend
 */
export async function processImageFile(file: File): Promise<ImageValidationResult> {
  // 1. Validar tamanho do arquivo
  if (file.size > MAX_SIZE_BYTES) {
    return {
      valid: false,
      error: "A imagem excede o limite estrito de 10MB permitido pelo sistema.",
    };
  }

  // 2. Extrair e validar o formato
  const extension = file.name.split(".").pop()?.toUpperCase() as ImageFormat;
  const mimeFormatMap: Record<string, ImageFormat> = {
    "image/png": "PNG",
    "image/jpeg": "JPEG",
    "image/jpg": "JPG",
    "image/gif": "GIF",
    "image/webp": "WEBP",
  };

  const detectedFormat = mimeFormatMap[file.type] || extension;
  const validFormats: ImageFormat[] = ["PNG", "JPG", "JPEG", "GIF", "WEBP"];

  if (!detectedFormat || !validFormats.includes(detectedFormat)) {
    return {
      valid: false,
      error: "Formato de imagem não suportado. Utilize PNG, JPG, JPEG, GIF ou WebP.",
    };
  }

  try {
    // 3. Converter para Base64
    const base64 = await fileToBase64(file);

    // 4. Validar dimensões da imagem (max 4096x4096px)
    const dimensions = await getImageDimensions(base64);
    if (dimensions.width > MAX_DIMENSION || dimensions.height > MAX_DIMENSION) {
      return {
        valid: false,
        error: `As dimensões da imagem (${dimensions.width}x${dimensions.height}px) excedem o limite máximo de ${MAX_DIMENSION}x${MAX_DIMENSION}px.`,
      };
    }

    return {
      valid: true,
      base64,
      format: detectedFormat,
      sizeBytes: file.size,
      width: dimensions.width,
      height: dimensions.height,
    };
  } catch (err) {
    return {
      valid: false,
      error: "Falha ao processar o arquivo de imagem.",
    };
  }
}

function fileToBase64(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result as string;
      // Remover cabeçalho data:image/...;base64, se presente
      const base64Data = result.includes(",") ? result.split(",")[1] : result;
      resolve(base64Data);
    };
    reader.onerror = (err) => reject(err);
    reader.readAsDataURL(file);
  });
}

function getImageDimensions(base64: string): Promise<{ width: number; height: number }> {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => {
      resolve({ width: img.width, height: img.height });
    };
    img.onerror = () => reject(new Error("Erro ao carregar dimensões da imagem."));
    img.src = `data:image/png;base64,${base64}`;
  });
}

/**
 * Estima a contagem de tokens aproximada baseada no tamanho da string de texto
 */
export function estimateTokenCount(text: string): number {
  if (!text || !text.trim()) return 0;
  // Regra empírica comum: ~4 caracteres por token em português/inglês
  return Math.ceil(text.trim().length / 4);
}
