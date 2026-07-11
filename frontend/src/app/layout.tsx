import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import { ThemeProvider } from "@/components/theme-provider";
import { Toaster } from "@/components/ui/sonner"; // 1. Importe o Toaster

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
      <body className={`${inter.className} antialiased`}>
        <ThemeProvider
          attribute="class"
          defaultTheme="dark" // Iniciando no modo escuro confortável
          enableSystem
          disableTransitionOnChange
        >
          {children}
          <Toaster position="top-right" richColors /> {/* 2. Adicione aqui */}
        </ThemeProvider>
      </body>
    </html>
  );
}
