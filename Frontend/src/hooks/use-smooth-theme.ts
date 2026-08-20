"use client";

import { useTheme } from "next-themes";
import { useCallback } from "react";

const TRANSITION_MS = 650;

export function useSmoothTheme() {
  const themeApi = useTheme();

  const setTheme = useCallback(
    (next: string) => {
      const root = document.documentElement;
      root.classList.add("theme-transition");
      themeApi.setTheme(next);
      window.setTimeout(() => {
        root.classList.remove("theme-transition");
      }, TRANSITION_MS);
    },
    [themeApi]
  );

  return { ...themeApi, setTheme };
}
