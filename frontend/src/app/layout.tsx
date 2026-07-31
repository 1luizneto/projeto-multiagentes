import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/theme-provider";
import { ThemeToggle } from "@/components/theme-toggle";
import { Toaster } from "@/components/ui/sonner";
import { SidebarProvider, SidebarTrigger } from "@/components/ui/sidebar";
import { AppSidebar } from "@/components/app-sidebar";
import { TooltipProvider } from "@/components/ui/tooltip"; // 1. Importado aqui

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "LLM Edge Dashboard",
  description: "Dashboard para testes de computação em borda de LLMs",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="pt-BR" suppressHydrationWarning>
      <body className={`${inter.className} antialiased flex h-screen overflow-hidden`}>
        <ThemeProvider
          attribute="class"
          defaultTheme="dark"
          enableSystem
          disableTransitionOnChange
        >
          {/* 2. Envolvendo a estrutura com o TooltipProvider */}
          <TooltipProvider>
            <SidebarProvider>
              <AppSidebar />

              {/* Removi o w-full. O flex-1 já preenche o espaço restante perfeitamente */}
              <main className="flex-1 overflow-y-auto relative bg-transparent">
                {/* Header nativo para o trigger no mobile */}
                <header className="sticky top-0 z-50 flex h-14 items-center justify-between gap-4 bg-background/80 px-4 backdrop-blur md:hidden">
                  <div className="flex items-center gap-4">
                    <SidebarTrigger />
                    <span className="font-bold text-sm">Menu</span>
                  </div>
                  <ThemeToggle />
                </header>

                {children}
              </main>
            </SidebarProvider>
          </TooltipProvider>

          <Toaster position="top-right" richColors />
        </ThemeProvider>
      </body>
    </html>
  );
}
