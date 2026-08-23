"use client";

import * as React from "react";
import { usePathname } from "next/navigation";
import { Search } from "lucide-react";
import { resolveSysPath } from "@/lib/site-nav";
import { CommandSearch } from "@/components/command-search";
import { SidebarTrigger } from "@/components/ui/sidebar";
import { HostMonitor } from "@/components/host-monitor";
import { useMonitorPreference } from "@/components/monitor-preference";

export function AppNavbar() {
  const pathname = usePathname();
  const [open, setOpen] = React.useState(false);
  const sysPath = resolveSysPath(pathname || "/");
  const { showMonitor } = useMonitorPreference();

  React.useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((v) => !v);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <>
      <header className="sticky top-0 z-40 flex h-12 items-center justify-between gap-4 border-b border-border bg-background/80 px-4 backdrop-blur-md md:px-6">
        <div className="flex min-w-0 items-center gap-3">
          <SidebarTrigger className="md:hidden" />
          <p className="truncate font-mono text-[11px] font-medium uppercase tracking-[0.18em] text-muted-foreground">
            <span className="mr-2 inline-block h-1.5 w-1.5 rounded-full bg-primary align-middle" />
            {sysPath}
          </p>
        </div>

        <div className="flex flex-1 items-center justify-end gap-3">
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="flex h-9 w-full max-w-lg items-center gap-2 rounded-sm border border-border bg-card/80 px-3 text-left font-mono text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
          >
            <Search className="h-3.5 w-3.5 shrink-0" />
            <span className="flex-1 truncate">Buscar</span>
            <kbd className="hidden rounded-sm border border-border bg-muted px-1.5 py-0.5 text-[10px] tracking-wider sm:inline">
              ⌘K
            </kbd>
          </button>
          {showMonitor && <HostMonitor />}
        </div>
      </header>
      <CommandSearch open={open} onOpenChange={setOpen} />
    </>
  );
}
