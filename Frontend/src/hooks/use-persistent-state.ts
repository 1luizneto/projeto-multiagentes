"use client";

import { useEffect, useRef, useState } from "react";

/**
 * useState que persiste em localStorage. Hidrata do armazenamento APÓS o mount
 * (seguro para SSR — não acessa localStorage no server), evitando mismatch de
 * hidratação. A leitura inicial usa `defaultValue`; se houver valor salvo, ele
 * é aplicado no primeiro efeito.
 */
export function usePersistentState<T>(
  key: string,
  defaultValue: T
): [T, React.Dispatch<React.SetStateAction<T>>] {
  const [value, setValue] = useState<T>(defaultValue);
  const hydrated = useRef(false);

  // Hidrata do localStorage uma vez, no client.
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(key);
      if (raw !== null) {
        setValue(JSON.parse(raw) as T);
      }
    } catch {
      /* ignora storage indisponível / JSON inválido */
    }
    hydrated.current = true;
  }, [key]);

  // Persiste a cada mudança (só depois de hidratar, para não sobrescrever o
  // valor salvo com o default no primeiro render).
  useEffect(() => {
    if (!hydrated.current) return;
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* ignora storage indisponível */
    }
  }, [key, value]);

  return [value, setValue];
}
