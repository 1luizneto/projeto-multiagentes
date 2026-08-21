"use client";

import * as React from "react";
import { Moon, Sun } from "lucide-react";
import { useSmoothTheme } from "@/hooks/use-smooth-theme";
import { motion } from "framer-motion";
import { Button } from "@/components/ui/button";

export function ThemeToggle() {
  const { theme, setTheme } = useSmoothTheme();
  const [mounted, setMounted] = React.useState(false);

  // Garante que o componente só renderize os ícones após montar no cliente
  React.useEffect(() => {
    setMounted(true);
  }, []);

  // Retorna um botão "fantasma" enquanto carrega para evitar erros de hidratação
  if (!mounted) {
    return (
      <Button
        variant="outline"
        size="icon"
        className="relative overflow-hidden border-border bg-background"
      >
        <span className="sr-only">Carregando tema...</span>
      </Button>
    );
  }

  return (
    <Button
      variant="outline"
      size="icon"
      className="relative overflow-hidden border-border bg-background hover:bg-secondary"
      onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
    >
      <motion.div
        initial={false}
        animate={{
          y: theme === "dark" ? -30 : 0,
          opacity: theme === "dark" ? 0 : 1,
        }}
        transition={{ type: "spring", stiffness: 300, damping: 20 }}
        className="absolute inset-0 flex items-center justify-center"
      >
        <Sun className="h-[1.2rem] w-[1.2rem] text-primary" />
      </motion.div>

      <motion.div
        initial={false}
        animate={{
          y: theme === "dark" ? 0 : 30,
          opacity: theme === "dark" ? 1 : 0,
        }}
        transition={{ type: "spring", stiffness: 300, damping: 20 }}
        className="absolute inset-0 flex items-center justify-center"
      >
        <Moon className="h-[1.2rem] w-[1.2rem] text-primary" />
      </motion.div>
      <span className="sr-only">Alternar tema</span>
    </Button>
  );
}