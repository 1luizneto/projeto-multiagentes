"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Server, Activity, Settings2, Sparkles, Moon, Sun, Cpu, PanelLeft, PanelRight } from "lucide-react";
import { useTheme } from "next-themes";
import { motion } from "framer-motion";
import { useState, useEffect } from "react";

import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from "@/components/ui/sidebar";

export function AppSidebar() {
  const pathname = usePathname();
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);

  // Extraímos o 'state' para saber exatamente quando ela está colapsada
  const { state, toggleSidebar } = useSidebar();

  useEffect(() => {
    setMounted(true);
  }, []);

  const navItems = [
    { title: "Hardware Profiles", icon: Server, url: "/hardware" },
  ];

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <div className="flex items-center justify-between w-full">

              {/* O Header agora é clicável quando colapsado */}
              <SidebarMenuButton
                size="lg"
                onClick={() => {
                  if (state === "collapsed") toggleSidebar();
                }}
                className={`data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground flex-1 ${
                  state === "collapsed" ? "cursor-pointer" : "cursor-default"
                }`}
              >
                {/* Container do Ícone com grupo para hover (Gemini Style) */}
                <div className="relative flex aspect-square size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground overflow-hidden group/icon">
                  {state === "expanded" ? (
                    // Se expandido, mostra só a CPU estática
                    <Cpu className="size-5" />
                  ) : (
                    // Se colapsado, aplica a animação no hover
                    <>
                      <Cpu className="absolute size-5 transition-transform duration-300 ease-in-out group-hover/icon:scale-0 group-hover/icon:-rotate-90" />
                      <PanelRight className="absolute size-5 scale-0 rotate-90 transition-transform duration-300 ease-in-out group-hover/icon:scale-100 group-hover/icon:rotate-0" />
                    </>
                  )}
                </div>

                <div className="grid flex-1 text-left text-sm leading-tight group-data-[collapsible=icon]:hidden">
                  <span className="truncate font-semibold tracking-tight">Acme Inc</span>
                  <span className="truncate text-xs text-muted-foreground">Enterprise Edge</span>
                </div>
              </SidebarMenuButton>

              {/* Botão de colapsar explícito (só aparece quando expandida) */}
              <button
                onClick={toggleSidebar}
                className="h-8 w-8 flex items-center justify-center rounded-md hover:bg-sidebar-accent group-data-[collapsible=icon]:hidden mr-1 text-sidebar-foreground/70 transition-colors"
                title="Colapsar Menu"
              >
                <PanelLeft className="h-5 w-5" />
              </button>
            </div>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <SidebarGroupLabel>HARDWARE</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {navItems.map((item) => (
                <SidebarMenuItem key={item.title}>
                  <SidebarMenuButton
                    asChild
                    isActive={pathname.startsWith(item.url) && (item.url !== "/" || pathname === "/")}
                    tooltip={item.title}
                  >
                    <Link href={item.url}>
                      <item.icon className="h-4 w-4" />
                      <span>{item.title}</span>
                    </Link>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton
              onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
              tooltip="Toggle Theme"
            >
              <div className="relative flex size-4 items-center justify-center shrink-0">
                {!mounted ? (
                  <div className="size-4 opacity-0" />
                ) : (
                  <>
                    <motion.div
                      initial={false}
                      animate={{ scale: theme === "dark" ? 0 : 1, rotate: theme === "dark" ? -90 : 0 }}
                      transition={{ type: "spring", stiffness: 300, damping: 20 }}
                      className="absolute"
                    >
                      <Sun className="size-4 text-primary" />
                    </motion.div>
                    <motion.div
                      initial={false}
                      animate={{ scale: theme === "dark" ? 1 : 0, rotate: theme === "dark" ? 0 : 90 }}
                      transition={{ type: "spring", stiffness: 300, damping: 20 }}
                      className="absolute"
                    >
                      <Moon className="size-4 text-primary" />
                    </motion.div>
                  </>
                )}
              </div>
              <span className="group-data-[collapsible=icon]:hidden">
                {!mounted ? "Tema" : theme === "dark" ? "Light Mode" : "Dark Mode"}
              </span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  );
}
