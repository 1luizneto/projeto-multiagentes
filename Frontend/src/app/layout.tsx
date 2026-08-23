import type { Metadata } from "next";
import { cookies } from "next/headers";
import { Inter, JetBrains_Mono } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/theme-provider";
import { Toaster } from "@/components/ui/sonner";
import { SidebarProvider } from "@/components/ui/sidebar";
import { AppSidebar } from "@/components/app-sidebar";
import { AppNavbar } from "@/components/app-navbar";
import { TooltipProvider } from "@/components/ui/tooltip";
import { MonitorPreferenceProvider } from "@/components/monitor-preference";

const inter = Inter({ subsets: ["latin"], variable: "--font-sans" });
const jetbrains = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains",
  weight: ["300", "400", "500", "600", "700"],
});

export const metadata: Metadata = {
  title: "Edge Computing LLM",
  description: "Simule ambientes de computação em borda e compare SLMs.",
};

export default async function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  // Restaura o estado aberto/recolhido do menu lateral a partir do cookie que
  // o SidebarProvider já grava no toggle — evita resetar (e sem flash de
  // hidratação, pois é resolvido no server).
  const cookieStore = await cookies();
  const sidebarOpen = cookieStore.get("sidebar_state")?.value !== "false";
  return (
    <html lang="pt-BR" suppressHydrationWarning>
      <body
        className={`${inter.variable} ${jetbrains.variable} ${inter.className} antialiased flex h-screen overflow-hidden`}
      >
        <ThemeProvider
          attribute="class"
          defaultTheme="dark"
          enableSystem
          disableTransitionOnChange={false}
        >
          <TooltipProvider>
            <MonitorPreferenceProvider>
              <SidebarProvider defaultOpen={sidebarOpen}>
                <AppSidebar />
                <main className="flex-1 overflow-y-auto relative bg-transparent">
                  <AppNavbar />
                  {children}
                </main>
              </SidebarProvider>
            </MonitorPreferenceProvider>
          </TooltipProvider>
          <Toaster position="top-right" richColors />
        </ThemeProvider>
      </body>
    </html>
  );
}
