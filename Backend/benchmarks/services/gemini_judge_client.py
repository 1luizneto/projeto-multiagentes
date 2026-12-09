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

_BATCH_JUDGE_PROMPT_TEMPLATE = """\
Você é um juiz imparcial avaliando a qualidade das respostas de vários \
modelos de linguagem, um item por vez. Julgue apenas correção e utilidade \
do CONTEÚDO de cada resposta — nunca formatação ou estilo.

Itens a avaliar (array JSON, um objeto por item):
{items_json}

Para CADA item do array acima, responda com um objeto contendo exatamente \
três campos:
- "execution_id": o mesmo valor de "execution_id" do item avaliado \
(ecoado sem alteração — é assim que o pareamento é feito, não pela posição).
- "score": float entre 0.0 e 1.0, onde 1.0 = a resposta corresponde \
totalmente ao gabarito em conteúdo (mesmo com palavras diferentes) e 0.0 = \
não corresponde.
- "rationale": string curta explicando a nota.

Responda com um array JSON contendo um desses objetos por item avaliado. \
Não inclua nenhum texto fora do array JSON.
"""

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

    def judge_batch(self, items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
        """022a (US1/US2/US3): avalia várias execuções numa única requisição
        — `items` é uma lista de `{execution_id, prompt_text,
        expected_response, generated_response}` (contracts/judge-batch.md).

        Devolve só os julgamentos válidos e reconhecidos, chaveados por
        `execution_id`. Um `execution_id` do lote ausente do dict de
        retorno significa: sem julgamento correspondente na resposta,
        formato inválido, ou `score` fora de `[0.0, 1.0]` (FR-004) — o
        chamador trata todos esses casos como uma falha isolada daquela
        execução, sem distinguir a causa. Um `execution_id` retornado que
        não pertencia ao lote enviado é descartado (FR-009, alucinação).

        Levanta exceção (não engole) quando a requisição falha ou o corpo
        não é parseável como um array de julgamentos — mesma política de
        `judge()`, e o chamador trata isso como falha do lote inteiro
        (FR-005)."""
        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise RuntimeError(
                "Avaliação de qualidade indisponível: GEMINI_API_KEY não"
                " configurada no ambiente do backend."
            )

        requested_ids = {item["execution_id"] for item in items}

        model = settings.GEMINI_MODEL
        url = f"{GEMINI_BASE_URL}/models/{model}:generateContent"
        items_payload = [
            {
                "execution_id": item["execution_id"],
                "prompt": item["prompt_text"],
                "expected_response": item["expected_response"],
                "generated_response": item["generated_response"],
            }
            for item in items
        ]
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "text": _BATCH_JUDGE_PROMPT_TEMPLATE.format(
                                items_json=json.dumps(items_payload, ensure_ascii=False)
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
            judged_list = json.loads(inner_text)
        except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as e:
            raise ValueError(
                f"Resposta do juiz de IA em formato inesperado: {e}"
            ) from e

        if not isinstance(judged_list, list):
            # /speckit-clarify (022a): JSON válido mas em estrutura
            # inesperada — mesma regra de resposta ilegível, sem tentar
            # extrair julgamento parcial (FR-005).
            raise ValueError(
                "Resposta do juiz de IA em formato inesperado: esperava um"
                " array de julgamentos."
            )

        results: dict[str, dict[str, Any]] = {}
        for judged_item in judged_list:
            if not isinstance(judged_item, dict):
                continue
            execution_id = judged_item.get("execution_id")
            if execution_id not in requested_ids:
                continue  # FR-009: descarta id que não pertence ao lote.
            try:
                score = float(judged_item["score"])
                rationale = str(judged_item["rationale"])
            except (KeyError, TypeError, ValueError):
                continue  # FR-004: item em formato inválido.
            if not (0.0 <= score <= 1.0):
                continue  # FR-004: score fora do intervalo válido.
            results[execution_id] = {
                "score": score,
                "rationale": rationale,
                "raw_response": body,
            }

        return results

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
            # A chave vai no header, não na URL: mensagens de erro do httpx
            # incluem a URL, e elas acabam em logs e relatórios.
            response = client.post(url, headers={"x-goog-api-key": api_key}, json=payload)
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
