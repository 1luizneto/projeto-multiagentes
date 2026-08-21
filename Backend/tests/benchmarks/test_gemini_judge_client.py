import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from benchmarks.services import GeminiJudgeClient


def _gemini_response(score=0.9, rationale="Corresponde ao gabarito."):
    """Monta o corpo de uma resposta 200 válida da API generateContent do
    Gemini — o texto útil vem serializado dentro de candidates[0].content.
    parts[0].text (responseMimeType=application/json, research.md Decisão 1)."""
    inner = json.dumps({"score": score, "rationale": rationale})
    return {"candidates": [{"content": {"parts": [{"text": inner}]}}]}


@pytest.fixture(autouse=True)
def gemini_settings(settings):
    """T006: chave/modelo configurados por padrão pra todos os testes desta
    classe — quem precisa testar a ausência da chave sobrescreve de novo."""
    settings.GEMINI_API_KEY = "test-key"
    settings.GEMINI_MODEL = "gemini-2.5-flash"


@pytest.mark.django_db
class TestGeminiJudgeClient:
    """T006 (US1): GeminiJudgeClient.judge — httpx sempre mockado, nenhuma
    chamada real ao Gemini (plan.md Testing)."""

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_monta_requisicao_corretamente(self, mock_client_class):
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = _gemini_response()
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        GeminiJudgeClient().judge(
            prompt_text="Qual a capital da França?",
            expected_response="Paris",
            generated_response="A capital é Paris.",
        )

        assert mock_client.post.called
        call = mock_client.post.call_args
        url = call.args[0] if call.args else call.kwargs.get("url")
        assert url.endswith("/models/gemini-2.5-flash:generateContent")
        assert call.kwargs["params"]["key"] == "test-key"
        body = call.kwargs["json"]
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        assert "Paris" in body["contents"][0]["parts"][0]["text"]

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_parseia_score_e_rationale_de_resposta_valida(self, mock_client_class):
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = _gemini_response(score=0.75, rationale="Parcialmente correto.")
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        result = GeminiJudgeClient().judge(
            prompt_text="Pergunta", expected_response="Gabarito", generated_response="Resposta",
        )

        assert result["score"] == 0.75
        assert result["rationale"] == "Parcialmente correto."
        assert result["raw_response"] == _gemini_response(score=0.75, rationale="Parcialmente correto.")

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_levanta_excecao_em_erro_http(self, mock_client_class):
        mock_response = MagicMock(status_code=403)
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "403", request=MagicMock(), response=mock_response
        )
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        with pytest.raises(Exception):
            GeminiJudgeClient().judge(
                prompt_text="P", expected_response="G", generated_response="R",
            )

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_levanta_excecao_em_timeout(self, mock_client_class):
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.side_effect = httpx.TimeoutException("timed out")

        with pytest.raises(httpx.TimeoutException):
            GeminiJudgeClient().judge(
                prompt_text="P", expected_response="G", generated_response="R",
            )

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_levanta_excecao_em_json_malformado(self, mock_client_class):
        mock_response = MagicMock(status_code=200)
        # candidates[0].content.parts[0].text não é um JSON válido.
        mock_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "isto não é JSON"}]}}]
        }
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        with pytest.raises(Exception):
            GeminiJudgeClient().judge(
                prompt_text="P", expected_response="G", generated_response="R",
            )

    @patch("benchmarks.services.gemini_judge_client.time.sleep")
    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_retry_em_429_ate_ter_sucesso(self, mock_client_class, mock_sleep):
        """429 (rate limit do tier gratuito) nas duas primeiras tentativas,
        sucesso na terceira — sem propagar erro, com espera entre elas."""
        response_429 = MagicMock(status_code=429, headers={})
        response_ok = MagicMock(status_code=200)
        response_ok.json.return_value = _gemini_response(score=0.9)
        response_ok.raise_for_status.return_value = None

        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.side_effect = [response_429, response_429, response_ok]

        result = GeminiJudgeClient().judge(
            prompt_text="P", expected_response="G", generated_response="R",
        )

        assert result["score"] == 0.9
        assert mock_client.post.call_count == 3
        assert mock_sleep.call_count == 2  # espera antes da 2ª e da 3ª tentativa

    @patch("benchmarks.services.gemini_judge_client.time.sleep")
    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_429_persistente_esgota_tentativas_e_propaga_erro(self, mock_client_class, mock_sleep):
        """429 em todas as tentativas -> continua propagando como erro (pra
        QualityJudgeService isolar a execução como falha, FR-006/US-22) —
        não trava indefinidamente."""
        response_429 = MagicMock(status_code=429, headers={})
        response_429.raise_for_status.side_effect = httpx.HTTPStatusError(
            "429", request=MagicMock(), response=response_429
        )
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = response_429

        with pytest.raises(httpx.HTTPStatusError):
            GeminiJudgeClient().judge(
                prompt_text="P", expected_response="G", generated_response="R",
            )

        # 1 tentativa inicial + 3 retries = 4 chamadas no total.
        assert mock_client.post.call_count == 4

    @patch("benchmarks.services.gemini_judge_client.time.sleep")
    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_retry_respeita_header_retry_after(self, mock_client_class, mock_sleep):
        """Quando o Gemini manda o header Retry-After, a espera usa esse
        valor em vez do backoff exponencial padrão."""
        response_429 = MagicMock(status_code=429, headers={"Retry-After": "5"})
        response_ok = MagicMock(status_code=200)
        response_ok.json.return_value = _gemini_response()
        response_ok.raise_for_status.return_value = None

        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.side_effect = [response_429, response_ok]

        GeminiJudgeClient().judge(
            prompt_text="P", expected_response="G", generated_response="R",
        )

        mock_sleep.assert_called_once_with(5.0)

    def test_sem_api_key_levanta_excecao_sem_tentar_chamada(self, settings):
        settings.GEMINI_API_KEY = None
        with pytest.raises(Exception):
            GeminiJudgeClient().judge(
                prompt_text="P", expected_response="G", generated_response="R",
            )
