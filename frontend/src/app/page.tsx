import Link from "next/link";
import { Cpu, FileText, ArrowRight, Activity, Server } from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";

export default function Home() {
  return (
    <div className="min-h-screen bg-background text-foreground flex flex-col">
      {/* Header */}
      <header className="border-b border-border bg-card/50 backdrop-blur-xs py-4 px-6">
        <div className="container mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="p-2 rounded-lg bg-primary/10 text-primary">
              <Activity className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-xl font-bold leading-none">Edge Computing LLM Benchmark</h1>
              <p className="text-xs text-muted-foreground mt-0.5">
                Plataforma de Avaliação de Modelos de Linguagem em Dispositivos Edge
              </p>
            </div>
          </div>
          <ThemeToggle />
        </div>
      </header>

      {/* Main Content */}
      <main className="container mx-auto px-6 py-12 flex-1 flex flex-col justify-center max-w-5xl">
        <div className="text-center max-w-2xl mx-auto mb-12">
          <h2 className="text-3xl sm:text-4xl font-extrabold tracking-tight mb-3">
            Painel Principal de Controle
          </h2>
          <p className="text-muted-foreground text-sm sm:text-base">
            Selecione um dos módulos do sistema para gerenciar perfis de hardware simulados ou configurar a suíte de prompts de teste para avaliação de SLMs e VLMs.
          </p>
        </div>

        {/* Action Cards */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Card Hardware */}
          <Link
            href="/hardware"
            className="group relative p-8 rounded-2xl border border-border bg-card hover:border-primary/50 transition-all shadow-xs hover:shadow-md flex flex-col justify-between"
          >
            <div>
              <div className="p-3 w-fit rounded-xl bg-blue-500/10 text-blue-500 mb-4 group-hover:scale-110 transition-transform">
                <Cpu className="h-7 w-7" />
              </div>
              <h3 className="text-xl font-bold mb-2 group-hover:text-primary transition-colors">
                Perfis de Hardware
              </h3>
              <p className="text-sm text-muted-foreground leading-relaxed">
                Cadastre e simule especificações de dispositivos edge (vCPUs, RAM, limites de sistema) para rodar experimentos isolados.
              </p>
            </div>
            <div className="mt-6 flex items-center text-sm font-semibold text-primary gap-1">
              Acessar Perfis de Hardware <ArrowRight className="h-4 w-4 group-hover:translate-x-1 transition-transform" />
            </div>
          </Link>

          {/* Card Prompts */}
          <Link
            href="/prompts"
            className="group relative p-8 rounded-2xl border border-border bg-card hover:border-primary/50 transition-all shadow-xs hover:shadow-md flex flex-col justify-between"
          >
            <div>
              <div className="p-3 w-fit rounded-xl bg-purple-500/10 text-purple-500 mb-4 group-hover:scale-110 transition-transform">
                <FileText className="h-7 w-7" />
              </div>
              <h3 className="text-xl font-bold mb-2 group-hover:text-primary transition-colors">
                Gerenciador de Prompts (US-06)
              </h3>
              <p className="text-sm text-muted-foreground leading-relaxed">
                Cadastre prompts textuais e multimodais (VLM) com imagens Base64, estimativa de tokens e ground-truth de avaliação.
              </p>
            </div>
            <div className="mt-6 flex items-center text-sm font-semibold text-primary gap-1">
              Acessar Gerenciador de Prompts <ArrowRight className="h-4 w-4 group-hover:translate-x-1 transition-transform" />
            </div>
          </Link>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-border py-4 text-center text-xs text-muted-foreground">
        Edge Computing LLM Benchmark Framework • 2026
      </footer>
    </div>
  );
}
