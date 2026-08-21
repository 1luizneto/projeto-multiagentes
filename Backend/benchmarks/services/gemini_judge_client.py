"""
US-22 — LLM-as-judge (Gemini).

Client HTTP fino sobre a API REST do Gemini (`generateContent`), via
`httpx` — já dependência do projeto (client Ollama em
`benchmark_executor.py`), sem adicionar a SDK oficial do Google (research.md
Decisão 1, Constitution Princípio VI). Não faz nenhuma decisão de negócio
(elegibilidade, persistência, isolamento de falha por execução) — isso é
`QualityJudgeService`. Coberto pela exceção de LLM-as-judge do Princípio I
da constituição (v1.1.0): só chamado a partir da ação explícita de
avaliação (`QualityJudgeService.evaluate_benchmark`), nunca automaticamente.
"""

import json
import time
from typing import Any

import httpx
from django.conf import settings

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"

# Retry específico pra 429 (Too Many Requests) — comum em chaves do tier
# gratuito do Gemini, que tem limite baixo de requisições por minuto. Sem
# isso, um lote de avaliações (US-22) que estoura o limite no meio falha
# em cascata a partir dali, mesmo sendo um erro transitório que uma
# segunda tentativa (com espera) resolveria na prática.
_MAX_RETRIES_429 = 3
_BASE_BACKOFF_SECONDS = 2.0

_JUDGE_PROMPT_TEMPLATE = """\
Você é um juiz imparcial avaliando a qualidade da resposta de um modelo de \
linguagem. Julgue apenas correção e utilidade do CONTEÚDO — nunca formatação \
ou estilo.

Prompt original:
{prompt_text}

Gabarito (resposta esperada):
{expected_response}

Resposta gerada pelo modelo avaliado:
{generated_response}

Responda em JSON com exatamente dois campos:
- "score": float entre 0.0 e 1.0, onde 1.0 = a resposta corresponde \
totalmente ao gabarito em conteúdo (mesmo com palavras diferentes) e 0.0 = \
não corresponde.
- "rationale": string curta explicando a nota.
"""


class GeminiJudgeClient:
    """Chama `POST {model}:generateContent` com `generationConfig.
    responseMimeType="application/json"` (research.md Decisão 1/2) —
    reduz o risco de resposta mal-formada em comparação a pedir "responda
    em JSON" só via instrução de texto."""

    def judge(
        self,
        prompt_text: str,
        expected_response: str,
        generated_response: str,
    ) -> dict[str, Any]:
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise RuntimeError(
                "Avaliação de qualidade indisponível: GEMINI_API_KEY não"
                " configurada no ambiente do backend."
            )

        model = settings.GEMINI_MODEL
        url = f"{GEMINI_BASE_URL}/models/{model}:generateContent"
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": _JUDGE_PROMPT_TEMPLATE.format(
                                prompt_text=prompt_text,
                                expected_response=expected_response,
                                generated_response=generated_response,
                            )
                        }
                    ]
                }
            ],
            "generationConfig": {"responseMimeType": "application/json"},
        }

        with httpx.Client(timeout=60.0) as client:
            body = self._post_with_429_retry(client, url, api_key, payload)

        try:
            inner_text = body["candidates"][0]["content"]["parts"][0]["text"]
            judged = json.loads(inner_text)
            score = float(judged["score"])
            rationale = str(judged["rationale"])
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as e:
            raise ValueError(
                f"Resposta do juiz de IA em formato inesperado: {e}"
            ) from e

        return {"score": score, "rationale": rationale, "raw_response": body}

    @staticmethod
    def _post_with_429_retry(
        client: httpx.Client, url: str, api_key: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        """Repete a chamada em caso de 429, com espera entre tentativas —
        respeita o header `Retry-After` quando presente, senão usa backoff
        exponencial (2s, 4s, 8s). Qualquer outro erro (4xx/5xx diferente de
        429, timeout) propaga imediatamente, sem retry — só 429 é
        considerado transitório o suficiente pra valer a pena tentar de
        novo (research.md)."""
        response = None
        for attempt in range(_MAX_RETRIES_429 + 1):
            response = client.post(url, params={"key": api_key}, json=payload)
            if response.status_code != 429:
                response.raise_for_status()
                return response.json()

            if attempt < _MAX_RETRIES_429:
                retry_after = response.headers.get("Retry-After")
                wait_seconds = (
                    float(retry_after)
                    if retry_after
                    else _BASE_BACKOFF_SECONDS * (2 ** attempt)
                )
                time.sleep(wait_seconds)

        # Esgotou as tentativas ainda em 429 — propaga como erro normal,
        # pra QualityJudgeService isolar essa execução como falha (FR-006),
        # igual a qualquer outro erro.
        response.raise_for_status()
