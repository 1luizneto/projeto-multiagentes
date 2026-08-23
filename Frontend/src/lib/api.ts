// src/lib/api.ts
const BASE_URL = "http://127.0.0.1:8000/api/v1"
  // process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000/api/v1";



export class APIError extends Error {
  status: number;
  data: any;

  constructor(message: string, status: number, data: any) {
    super(message);
    this.name = "APIError";
    this.status = status;
    this.data = data;
  }
}

export async function fetchAPI(endpoint: string, options: RequestInit = {}) {
  let token = null;
  if (typeof window !== "undefined") {
    token = localStorage.getItem("access_token");
  }

  const headers: HeadersInit = {
    "Content-Type": "application/json",
    "ngrok-skip-browser-warning": "true",
    ...(options.headers as object),
  };

  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(`${BASE_URL}${endpoint}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    const errorData = await response.json().catch(() => null);
    const detail = errorData?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : `Erro na requisição: ${response.status}`;
    throw new APIError(message, response.status, errorData);
  }

  if (response.status === 204) return null;

  return response.json();
}
