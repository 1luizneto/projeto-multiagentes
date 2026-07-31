"use client"

import * as React from "react"
import Link from "next/link"
import { usePathname } from "next/navigation"
import { useTheme } from "next-themes"
import {
  CalendarIcon,
  HomeIcon,
  ServerIcon,
  SettingsIcon,
  TerminalIcon,
  CpuIcon,
  SunIcon,
  MoonIcon,
} from "lucide-react"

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
  SidebarRail,
} from "@/components/ui/sidebar"
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover"
import { cn } from "@/lib/utils"

const data = {
  navMain: [
    {
      title: "Geral",
      items: [
        {
          title: "Dashboard",
          url: "/",
          icon: HomeIcon,
        },
        {
          title: "Histórico",
          url: "/history",
          icon: CalendarIcon,
        },
      ],
    },
    {
      title: "Borda",
      items: [
        {
          title: "Hardware",
          url: "/hardware",
          icon: CpuIcon,
        },
        {
          title: "Servidores",
          url: "/servers",
          icon: ServerIcon,
        },
        {
          title: "Console",
          url: "/console",
          icon: TerminalIcon,
        },
      ],
    },
  ],
}

function MenuItem({
  children,
  className,
}: {
  children: React.ReactNode
  className?: string
}) {
  return (
    <button
      type="button"
      className={cn(
        "w-full cursor-pointer rounded-sm px-2 py-1.5 text-left text-sm transition-colors hover:bg-accent hover:text-accent-foreground focus:bg-accent focus:text-accent-foreground focus:outline-none",
        className,
      )}
    >
      {children}
    </button>
  )
}

export function AppSidebar({ ...props }: React.ComponentProps<typeof Sidebar>) {
  const pathname = usePathname()
  const { theme, setTheme } = useTheme()

  return (
    <Sidebar {...props}>
      <SidebarHeader>
        <SidebarMenu>
          <SidebarMenuItem>
            <SidebarMenuButton size="lg" asChild>
              <Link href="/">
                <div className="bg-sidebar-primary text-sidebar-primary-foreground flex aspect-square size-8 items-center justify-center rounded-lg">
                  <CpuIcon className="size-4" />
                </div>
                <div className="flex flex-col gap-0.5 leading-none">
                  <span className="font-semibold">LLM Edge</span>
                  <span className="text-xs opacity-70">Dashboard</span>
                </div>
              </Link>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarHeader>

      <SidebarContent>
        {data.navMain.map((group) => (
          <SidebarGroup key={group.title}>
            <SidebarGroupLabel>{group.title}</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {group.items.map((item) => {
                  const isActive =
                    item.url === "/"
                      ? pathname === "/"
                      : pathname?.startsWith(item.url)
                  return (
                    <SidebarMenuItem key={item.title}>
                      <SidebarMenuButton asChild isActive={isActive}>
                        <Link href={item.url}>
                          <item.icon className="size-4" />
                          <span>{item.title}</span>
                        </Link>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  )
                })}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        ))}
      </SidebarContent>

      <SidebarFooter>
        <SidebarMenu>
          <SidebarMenuItem>
            <Popover>
              <PopoverTrigger asChild>
                <SidebarMenuButton className="cursor-pointer">
                  <SettingsIcon className="size-4" />
                  <span>Configurações</span>
                </SidebarMenuButton>
              </PopoverTrigger>
              <PopoverContent
                side="top"
                align="start"
                sideOffset={0}
                className="w-60 p-0"
              >
                <div className="px-2 py-1.5">
                  <p className="text-sm font-semibold">Configurações</p>
                  <p className="text-xs text-muted-foreground">
                    LLM Edge Dashboard
                  </p>
                </div>

                <div className="mx-2 h-px bg-border" />

                <div className="grid grid-cols-2 gap-1 p-2">
                  <button
                    type="button"
                    onClick={() => setTheme("light")}
                    className={cn(
                      "flex cursor-pointer items-center justify-center gap-1.5 rounded-sm px-2 py-1.5 text-xs font-medium transition-colors",
                      theme === "light"
                        ? "bg-accent text-accent-foreground"
                        : "hover:bg-accent/50 text-muted-foreground",
                    )}
                  >
                    <SunIcon className="size-3.5" />
                    Claro
                  </button>
                  <button
                    type="button"
                    onClick={() => setTheme("dark")}
                    className={cn(
                      "flex cursor-pointer items-center justify-center gap-1.5 rounded-sm px-2 py-1.5 text-xs font-medium transition-colors",
                      theme === "dark"
                        ? "bg-accent text-accent-foreground"
                        : "hover:bg-accent/50 text-muted-foreground",
                    )}
                  >
                    <MoonIcon className="size-3.5" />
                    Escuro
                  </button>
                </div>

                <div className="mx-2 h-px bg-border" />

                <div className="space-y-0.5 p-1">
                  <MenuItem>Preferências</MenuItem>
                  <MenuItem>Meu Perfil</MenuItem>
                  <MenuItem>Organizações</MenuItem>
                </div>

                <div className="mx-2 h-px bg-border" />

                <div className="p-1">
                  <MenuItem className="text-red-500 hover:bg-red-500/10 hover:text-red-500 focus:bg-red-500/10 focus:text-red-500">
                    Sair
                  </MenuItem>
                </div>
              </PopoverContent>
            </Popover>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>

      <SidebarRail />
    </Sidebar>
  )
}