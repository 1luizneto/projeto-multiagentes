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
  // Pula a primeira execução do efeito de persistência — no mount o `value`
  // ainda é o default (a hidratação abaixo é que aplica o valor salvo). Sem
  // isso, essa primeira escrita sobrescreveria o valor salvo com o default.
  const skipNextPersist = useRef(true);

  // Hidrata do localStorage uma vez, no client.
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(key);
      if (raw !== null) {
        // Hidratação pós-mount é proposital: ler o localStorage no render
        // (server) causaria mismatch de hidratação. Aqui é seguro.
        // eslint-disable-next-line react-hooks/set-state-in-effect
        setValue(JSON.parse(raw) as T);
      }
    } catch {
      /* ignora storage indisponível / JSON inválido */
    }
  }, [key]);

  // Persiste a cada mudança real (depois do mount/hidratação).
  useEffect(() => {
    if (skipNextPersist.current) {
      skipNextPersist.current = false;
      return;
    }
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* ignora storage indisponível */
    }
  }, [key, value]);

  return [value, setValue];
}
