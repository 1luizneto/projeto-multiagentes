"use client";

import * as React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Server,
  Activity,
  Moon,
  Sun,
  Cpu,
  PanelLeft,
  PanelRight,
  Settings,
  LogOut,
  LayoutDashboard,
  TerminalSquare,
  BarChart3,
  Scale,
  Boxes,
  ChevronRight,
  ListChecks,
} from "lucide-react";
import { useSmoothTheme } from "@/hooks/use-smooth-theme";
import { Switch } from "@/components/ui/switch";
import { useMonitorPreference } from "@/components/monitor-preference";
import { motion, AnimatePresence } from "framer-motion";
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
  SidebarMenuSub,
  SidebarMenuSubButton,
  SidebarMenuSubItem,
  useSidebar,
} from "@/components/ui/sidebar";

export function AppSidebar() {
  const pathname = usePathname();
  const { theme, setTheme } = useSmoothTheme();
  const [mounted, setMounted] = useState(false);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const { state, toggleSidebar } = useSidebar();
  const { showMonitor, setShowMonitor } = useMonitorPreference();

  useEffect(() => {
    setMounted(true);
  }, []);

  const topItems = [
    { title: "Dashboard", icon: LayoutDashboard, url: "/" },
    { title: "Hardware Profiles", icon: Server, url: "/hardware" },
    { title: "Modelos", icon: Boxes, url: "/modelos" },
  ];

  // Benchmarks é um grupo pai colapsável (não navega). "Execuções" assume a
  // página que era a de Benchmarks (/benchmarks).
  const benchmarksSubItems = [
    { title: "Execuções", icon: ListChecks, url: "/benchmarks" },
    { title: "Prompts", icon: TerminalSquare, url: "/prompts" },
    { title: "Resultados", icon: BarChart3, url: "/resultados" },
    { title: "Comparar", icon: Scale, url: "/comparar" },
  ];

  const isSubActive = (url: string) => pathname.startsWith(url);
  const benchmarksActive = benchmarksSubItems.some((s) => isSubActive(s.url));
  // Abre o grupo por padrão quando a rota atual pertence a ele.
  const [benchOpen, setBenchOpen] = useState(benchmarksActive);

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <div className="flex items-center justify-between w-full">
              <SidebarMenuButton
                size="lg"
                onClick={() => {
                  if (state === "collapsed") toggleSidebar();
                }}
                className={`data-[state=open]:bg-sidebar-accent data-[state=open]:text-sidebar-accent-foreground flex-1 ${
                  state === "collapsed" ? "cursor-pointer" : "cursor-default"
                }`}
              >
                <div className="relative flex aspect-square size-8 items-center justify-center rounded-lg bg-primary text-primary-foreground overflow-hidden group/icon">
                  {state === "expanded" ? (
                    <Cpu className="size-5" />
                  ) : (
                    <>
                      <Cpu className="absolute size-5 transition-transform duration-300 ease-in-out group-hover/icon:scale-0 group-hover/icon:-rotate-90" />
                      <PanelRight className="absolute size-5 scale-0 rotate-90 transition-transform duration-300 ease-in-out group-hover/icon:scale-100 group-hover/icon:rotate-0" />
                    </>
                  )}
                </div>

                <div className="grid flex-1 text-left text-sm leading-tight group-data-[collapsible=icon]:hidden">
                  <span className="truncate font-semibold tracking-tight">Edge LLM</span>
                  <span className="truncate text-xs text-muted-foreground">Enterprise Edge</span>
                </div>
              </SidebarMenuButton>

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
          <SidebarGroupLabel className="font-mono text-[10px] tracking-widest">WORKSPACE</SidebarGroupLabel>
          <SidebarGroupContent>
            <SidebarMenu>
              {topItems.map((item) => (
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

              {/* Benchmarks: grupo pai colapsável (não navega) */}
              <SidebarMenuItem>
                <SidebarMenuButton
                  onClick={() => setBenchOpen((o) => !o)}
                  isActive={benchmarksActive}
                  tooltip="Benchmarks"
                  className="cursor-pointer"
                >
                  <Activity className="h-4 w-4" />
                  <span>Benchmarks</span>
                  <motion.span
                    animate={{ rotate: benchOpen ? 90 : 0 }}
                    transition={{ type: "spring", stiffness: 200, damping: 20 }}
                    className="ml-auto flex items-center group-data-[collapsible=icon]:hidden"
                  >
                    <ChevronRight className="h-4 w-4" />
                  </motion.span>
                </SidebarMenuButton>

                <AnimatePresence initial={false}>
                  {benchOpen && (
                    <motion.div
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.2 }}
                      className="overflow-hidden group-data-[collapsible=icon]:hidden"
                    >
                      <SidebarMenuSub>
                        {benchmarksSubItems.map((sub) => (
                          <SidebarMenuSubItem key={sub.title}>
                            <SidebarMenuSubButton asChild isActive={isSubActive(sub.url)}>
                              <Link href={sub.url}>
                                <sub.icon className="h-4 w-4" />
                                <span>{sub.title}</span>
                              </Link>
                            </SidebarMenuSubButton>
                          </SidebarMenuSubItem>
                        ))}
                      </SidebarMenuSub>
                    </motion.div>
                  )}
                </AnimatePresence>
              </SidebarMenuItem>
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <SidebarMenu>
          <AnimatePresence>
            {isSettingsOpen && (
              <motion.div
                initial={{ opacity: 0, y: 10, height: 0 }}
                animate={{ opacity: 1, y: 0, height: "auto" }}
                exit={{ opacity: 0, y: 10, height: 0 }}
                className="flex flex-col gap-1 overflow-hidden"
              >
                <SidebarMenuItem>
                  <div className="flex items-center justify-between gap-2 rounded-md px-2 py-1.5 group-data-[collapsible=icon]:hidden">
                    <span className="font-mono text-xs uppercase tracking-wider text-sidebar-foreground/80">
                      Exibir Monitor
                    </span>
                    <Switch checked={showMonitor} onCheckedChange={setShowMonitor} />
                  </div>
                </SidebarMenuItem>

                <SidebarMenuItem>
                  <SidebarMenuButton
                    onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
                    tooltip="Mudar Tema"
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
                    <span className="group-data-[collapsible=icon]:hidden font-mono text-xs uppercase tracking-wider">
                      {!mounted ? "Tema" : theme === "dark" ? "Light Mode" : "Dark Mode"}
                    </span>
                  </SidebarMenuButton>
                </SidebarMenuItem>

                <SidebarMenuItem>
                  <SidebarMenuButton tooltip="Sair" className="group text-destructive hover:text-destructive hover:bg-destructive/10">
                    <motion.div
                      whileHover={{ scale: 1.15 }}
                      transition={{ type: "spring", stiffness: 400, damping: 10 }}
                      className="flex size-4 items-center justify-center shrink-0"
                    >
                      {/* O translate-x-0.5 no group-hover dá a sensação da porta/seta se movendo */}
                      <LogOut className="size-4 transition-transform duration-300 group-hover:translate-x-0.5" />
                    </motion.div>
                    <span className="group-data-[collapsible=icon]:hidden font-mono text-xs uppercase tracking-wider">
                      Sair
                    </span>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              </motion.div>
            )}
          </AnimatePresence>

          <SidebarMenuItem>
            <SidebarMenuButton
              onClick={() => setIsSettingsOpen(!isSettingsOpen)}
              tooltip="Configurações"
              className={isSettingsOpen ? "bg-sidebar-accent text-sidebar-accent-foreground" : ""}
            >
              <motion.div
                animate={{ rotate: isSettingsOpen ? 90 : 0 }}
                transition={{ type: "spring", stiffness: 200, damping: 20 }}
                className="flex size-4 items-center justify-center shrink-0"
              >
                <Settings className="size-4" />
              </motion.div>
              <span className="group-data-[collapsible=icon]:hidden font-mono text-xs uppercase tracking-wider">
                Configurações
              </span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  );
}