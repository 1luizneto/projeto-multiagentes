"use client";

import * as React from "react";
import { X, Check, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";

export interface MultiSelectProps {
  options: { label: React.ReactNode; value: string }[];
  value: string[];
  onValueChange: (value: string[]) => void;
  placeholder?: string;
  maxCount?: number;
}

export function MultiSelect({
  options,
  value,
  onValueChange,
  placeholder = "Selecione...",
  maxCount = 10,
}: MultiSelectProps) {
  const [open, setOpen] = React.useState(false);

  const toggleOption = (optionValue: string) => {
    if (value.includes(optionValue)) {
      onValueChange(value.filter((v) => v !== optionValue));
    } else {
      if (value.length < maxCount) {
        onValueChange([...value, optionValue]);
      } else {
        alert(`Você só pode selecionar até ${maxCount} opções.`);
      }
    }
  };

  const handleClear = (e: React.MouseEvent) => {
    e.stopPropagation();
    onValueChange([]);
  };

  const selectedOptions = options.filter((o) => value.includes(o.value));

  return (
    <div className="relative w-full">
      {/* Gatilho Principal */}
      <div
        onClick={() => setOpen(!open)}
        className="flex min-h-[44px] w-full items-center justify-between rounded-sm border-2 border-border bg-background/50 px-3 py-2 text-sm ring-offset-background focus:outline-none focus:ring-2 focus:ring-primary/50 cursor-pointer font-mono transition-colors hover:border-primary/50"
      >
        <div className="flex min-w-0 flex-wrap gap-1.5">
          {selectedOptions.length === 0 && (
            <span className="text-muted-foreground">{placeholder}</span>
          )}
          {selectedOptions.map((option) => (
            <span
              key={option.value}
              className="flex min-w-0 max-w-full items-center gap-1 rounded-sm bg-secondary px-2 py-1 text-xs font-semibold text-secondary-foreground"
            >
              {option.label}
              <X
                className="h-3 w-3 cursor-pointer opacity-70 hover:opacity-100 hover:text-destructive transition-colors"
                onClick={(e) => {
                  e.stopPropagation();
                  toggleOption(option.value);
                }}
              />
            </span>
          ))}
        </div>
        <div className="flex items-center gap-2">
          {value.length > 0 && (
            <X
              className="h-4 w-4 text-muted-foreground cursor-pointer hover:text-foreground transition-colors"
              onClick={handleClear}
            />
          )}
          <ChevronDown className={`h-4 w-4 opacity-50 transition-transform ${open ? "rotate-180" : ""}`} />
        </div>
      </div>

      {/* Dropdown Menu */}
      {open && (
        <>
          {/* Overlay invisível para fechar ao clicar fora */}
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />

          <div className="absolute top-full left-0 z-50 mt-1 max-h-52 w-full overflow-y-auto rounded-sm border-2 border-border bg-popover text-popover-foreground shadow-xl font-mono">
            <div className="p-1 space-y-0.5">
              {options.map((option) => {
                const isSelected = value.includes(option.value);
                return (
                  <div
                    key={option.value}
                    onClick={() => toggleOption(option.value)}
                    className={cn(
                      "relative flex w-full cursor-pointer select-none items-center rounded-sm py-2 pl-8 pr-3 text-xs outline-none transition-colors hover:bg-accent hover:text-accent-foreground",
                      isSelected ? "bg-primary/10 text-primary font-bold" : ""
                    )}
                  >
                    <span className="absolute left-2 flex h-3.5 w-3.5 items-center justify-center">
                      {isSelected && <Check className="h-3.5 w-3.5" />}
                    </span>
                    <span className="min-w-0 flex-1">{option.label}</span>
                  </div>
                );
              })}
              {options.length === 0 && (
                <div className="py-4 text-center text-xs text-muted-foreground">
                  Nenhuma opção encontrada.
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
