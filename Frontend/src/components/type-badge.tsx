import { Badge } from "@/components/ui/badge";
import { kindLabel, kindColorClass } from "@/lib/model-utils";

// Badge padrão de tipo (Textual/Multimodal) usado na tela de Modelos e nos
// selects de modelos/prompts — mesma aparência em todos os locais.
export function TypeBadge({ kind, className }: { kind: string; className?: string }) {
  return (
    <Badge
      variant="outline"
      className={`rounded-sm font-mono text-[10px] font-bold uppercase ${kindColorClass(kind)} ${className ?? ""}`}
    >
      {kindLabel(kind)}
    </Badge>
  );
}
