import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function formatModelDisplayName(name?: string | null, tag?: string | null): string {
  if (!name) return "—";
  // If the name already contains the tag (e.g. 'llama3.2:1b'), return as is
  if (name.includes(":")) return name;
  if (!tag || tag === "latest") return name;
  return `${name}:${tag}`;
}

