"use client";

import * as React from "react";
import { usePersistentState } from "@/hooks/use-persistent-state";

type MonitorPreference = {
  showMonitor: boolean;
  setShowMonitor: React.Dispatch<React.SetStateAction<boolean>>;
};

const MonitorPreferenceContext = React.createContext<MonitorPreference | null>(null);

// Preferência "EXIBIR MONITOR", persistida em localStorage e compartilhada
// entre a navbar (que mostra o monitor) e o sidebar (que tem o toggle).
export function MonitorPreferenceProvider({ children }: { children: React.ReactNode }) {
  const [showMonitor, setShowMonitor] = usePersistentState<boolean>("showMonitor", true);
  return (
    <MonitorPreferenceContext.Provider value={{ showMonitor, setShowMonitor }}>
      {children}
    </MonitorPreferenceContext.Provider>
  );
}

export function useMonitorPreference(): MonitorPreference {
  const ctx = React.useContext(MonitorPreferenceContext);
  if (!ctx) {
    throw new Error("useMonitorPreference deve ser usado dentro de MonitorPreferenceProvider");
  }
  return ctx;
}
