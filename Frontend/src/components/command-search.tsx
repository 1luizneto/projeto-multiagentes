"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { SITE_ROUTES, matchesQuery, type SiteRoute } from "@/lib/site-nav";
import { fetchAPI } from "@/lib/api";
import { promptService } from "@/lib/services/prompt-service";
import { cn } from "@/lib/utils";

type Hit = SiteRoute & { dynamic?: boolean };

export function CommandSearch({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const [query, setQuery] = React.useState("");
  const [dynamicHits, setDynamicHits] = React.useState<Hit[]>([]);
  const [active, setActive] = React.useState(0);
  const inputRef = React.useRef<HTMLInputElement>(null);

  React.useEffect(() => {
    if (!open) {
      setQuery("");
      setActive(0);
      return;
    }
    const t = window.setTimeout(() => inputRef.current?.focus(), 30);
    let cancelled = false;
    (async () => {
      try {
        const [hw, benches, prompts] = await Promise.all([
          fetchAPI("/hardware-profiles/").catch(() => []),
          fetchAPI("/benchmarks/benchmarks/").catch(() => []),
          promptService.getPrompts().catch(() => []),
        ]);
        if (cancelled) return;
        const extra: Hit[] = [];
        (hw || []).forEach((p: { id: number; name: string }) => {
          extra.push({
            href: `/hardware/${p.id}`,
            title: p.name,
            sysPath: `/SYS/ENV/EDGE_DEVICES/${p.name.toUpperCase()}.CFG`,
            keywords: ["hardware", p.name.toLowerCase()],
            group: "Pages",
            dynamic: true,
          });
        });
        (benches || []).forEach((b: { id: string; name: string }) => {
          extra.push({
            href: `/benchmarks/${b.id}`,
            title: b.name,
            sysPath: `/SYS/TASKS/BENCHMARKS/${String(b.id).slice(0, 8).toUpperCase()}`,
            keywords: ["benchmark", b.name.toLowerCase()],
            group: "Pages",
            dynamic: true,
          });
        });
        (prompts || []).slice(0, 40).forEach((p: { id: string; label: string }) => {
          extra.push({
            href: "/prompts",
            title: p.label,
            sysPath: `/SYS/LIB/PROMPTS/${p.label.toUpperCase()}`,
            keywords: ["prompt", p.label.toLowerCase()],
            group: "Pages",
            dynamic: true,
          });
        });
        setDynamicHits(extra);
      } catch {
        setDynamicHits([]);
      }
    })();
    return () => {
      cancelled = true;
      window.clearTimeout(t);
    };
  }, [open]);

  const hits = React.useMemo(() => {
    const staticHits = SITE_ROUTES.filter((r) => matchesQuery(r, query));
    const dyn = dynamicHits.filter((r) => matchesQuery(r, query));
    return [...staticHits, ...dyn].slice(0, 12);
  }, [query, dynamicHits]);

  React.useEffect(() => {
    setActive(0);
  }, [query, hits.length]);

  const go = (href: string) => {
    onOpenChange(false);
    router.push(href);
  };

  React.useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onOpenChange(false);
      if (e.key === "ArrowDown") {
        e.preventDefault();
        setActive((i) => Math.min(i + 1, hits.length - 1));
      }
      if (e.key === "ArrowUp") {
        e.preventDefault();
        setActive((i) => Math.max(i - 1, 0));
      }
      if (e.key === "Enter" && hits[active]) {
        e.preventDefault();
        go(hits[active].href);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, hits, active, onOpenChange]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[80] flex items-start justify-center px-4 pt-[12vh]">
      <button
        type="button"
        className="absolute inset-0 bg-black/55 backdrop-blur-[2px]"
        aria-label="Fechar busca"
        onClick={() => onOpenChange(false)}
      />
      <div className="relative z-10 w-full max-w-xl overflow-hidden rounded-sm border-2 border-border bg-card shadow-2xl">
        <div className="flex items-center gap-2 border-b border-border px-3">
          <Search className="h-4 w-4 text-muted-foreground" />
          <input
            ref={inputRef}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search documentation..."
            className="h-12 w-full bg-transparent font-mono text-sm outline-none placeholder:text-muted-foreground"
          />
        </div>
        <div className="max-h-[min(360px,50vh)] overflow-y-auto p-2">
          <p className="px-2 py-1.5 font-mono text-[10px] uppercase tracking-widest text-muted-foreground">
            Pages
          </p>
          {hits.length === 0 ? (
            <p className="px-3 py-6 text-center font-mono text-xs text-muted-foreground">
              Nenhum resultado.
            </p>
          ) : (
            hits.map((hit, i) => (
              <button
                key={`${hit.href}-${hit.title}`}
                type="button"
                onClick={() => go(hit.href)}
                onMouseEnter={() => setActive(i)}
                className={cn(
                  "flex w-full items-center gap-3 rounded-sm px-3 py-2 text-left font-mono text-sm transition-colors",
                  i === active
                    ? "bg-secondary text-foreground"
                    : "text-muted-foreground hover:bg-secondary/60"
                )}
              >
                <span className="text-muted-foreground">→</span>
                <span className="truncate">{hit.title}</span>
                <span className="ml-auto truncate text-[10px] uppercase tracking-wider opacity-60">
                  {hit.sysPath}
                </span>
              </button>
            ))
          )}
        </div>
        <div className="flex items-center justify-between border-t border-border bg-muted/40 px-3 py-2 font-mono text-[10px] uppercase tracking-widest text-muted-foreground">
          <span>↵ Go to page</span>
          <span>ESC close</span>
        </div>
      </div>
    </div>
  );
}
