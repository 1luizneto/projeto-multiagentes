// src/lib/api.ts
const BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";

export async function fetchAPI(endpoint: string, options: RequestInit = {}) {
  // Pegue o token de onde você estiver salvando (localStorage, cookies, NextAuth, etc.)
  // Exemplo usando localStorage (ajuste conforme a sua implementação real):
  let token = null;
  if (typeof window !== "undefined") {
    token = localStorage.getItem("access_token");
  }

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    // Necessário enquanto o backend estiver exposto via túnel ngrok (plano
    // free): sem esse header, o ngrok intercepta a requisição com uma
    // página de aviso HTML antes de chegar no Django — e essa página não
    // tem CORS, o que o navegador reporta (de forma enganosa) como erro
    // de CORS do próprio backend.
    "ngrok-skip-browser-warning": "true",
    ...(options.headers as object),
  };

  // Se houver token, adiciona o Bearer (ajuste para 'Token' se usar DRF TokenAuth tradicional)
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  // Se usar Session Authentication do Django (sem JWT), descomente a linha abaixo:
  // options.credentials = "include";

  const response = await fetch(`${BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    throw new Error(errorData?.detail || `Erro na requisição: ${response.status}`);
  }

  // Retorna vazio se for status 204 (No Content - Exclusão)
  if (response.status === 204) return null;

  return response.json();
}
