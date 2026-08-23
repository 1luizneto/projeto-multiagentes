"use client";

import { Scale, Loader2 } from "lucide-react";

// Placeholder — US3 (RNF-04) implementa a comparação entre dois
// benchmarks distintos aqui (GET /benchmarks/benchmarks/comparar/).
// Ver specs/rnf04-usabilidade-interface-web/tasks.md, T016-T020.
export default function CompararPage() {
  return (
    <div className="mx-auto flex min-h-[60vh] max-w-5xl flex-col items-center justify-center gap-3 p-6 text-center font-mono">
      <Scale className="h-8 w-8 text-primary" />
      <p className="text-sm font-semibold text-foreground">Comparar Benchmarks</p>
      <p className="flex items-center gap-2 text-xs text-muted-foreground">
        <Loader2 className="h-3.5 w-3.5 animate-spin" /> Em construção
      </p>
    </div>
  );
}
