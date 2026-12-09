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


def _gemini_batch_response(judgments):
    """022a: mesmo formato de `_gemini_response`, mas o texto interno é um
    array JSON de julgamentos — `judgments` é uma lista de dicts, cada um
    tipicamente `{"execution_id": ..., "score": ..., "rationale": ...}`."""
    inner = json.dumps(judgments)
    return {"candidates": [{"content": {"parts": [{"text": inner}]}}]}


def _batch_item(execution_id, prompt_text="Pergunta", expected_response="Gabarito", generated_response="Resposta"):
    return {
        "execution_id": execution_id,
        "prompt_text": prompt_text,
        "expected_response": expected_response,
        "generated_response": generated_response,
    }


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
        assert call.kwargs["headers"]["x-goog-api-key"] == "test-key"
        assert "params" not in call.kwargs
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


@pytest.mark.django_db
class TestGeminiJudgeClientBatch:
    """022a: GeminiJudgeClient.judge_batch — agrupa várias execuções numa
    única requisição (contracts/judge-batch.md). httpx sempre mockado."""

    # --- T003 (US1): caminho feliz, resposta completa e válida ---

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_monta_uma_unica_requisicao_com_todos_os_itens_do_lote(self, mock_client_class):
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = _gemini_batch_response(
            [
                {"execution_id": "e1", "score": 0.9, "rationale": "Ótimo."},
                {"execution_id": "e2", "score": 0.4, "rationale": "Parcial."},
            ]
        )
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        result = GeminiJudgeClient().judge_batch(
            [
                _batch_item("e1", generated_response="Resposta 1"),
                _batch_item("e2", generated_response="Resposta 2"),
            ]
        )

        assert mock_client.post.call_count == 1  # 1 única requisição pro lote inteiro.
        call = mock_client.post.call_args
        body = call.kwargs["json"]
        assert "Resposta 1" in body["contents"][0]["parts"][0]["text"]
        assert "Resposta 2" in body["contents"][0]["parts"][0]["text"]
        assert body["generationConfig"]["responseMimeType"] == "application/json"

        assert result["e1"] == {"score": 0.9, "rationale": "Ótimo.", "raw_response": mock_response.json.return_value}
        assert result["e2"] == {"score": 0.4, "rationale": "Parcial.", "raw_response": mock_response.json.return_value}

    # --- T010-T012 (US2): isolamento por item ---

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_execution_id_ausente_na_resposta_fica_fora_do_dict(self, mock_client_class):
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = _gemini_batch_response(
            [{"execution_id": "e1", "score": 0.9, "rationale": "Ótimo."}]  # e2 ausente.
        )
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        result = GeminiJudgeClient().judge_batch(
            [_batch_item("e1"), _batch_item("e2")]
        )

        assert "e1" in result
        assert "e2" not in result

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_score_fora_do_intervalo_ou_invalido_descarta_so_aquele_item(self, mock_client_class):
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = _gemini_batch_response(
            [
                {"execution_id": "e1", "score": 0.9, "rationale": "Ótimo."},
                {"execution_id": "e2", "score": 1.5, "rationale": "Fora do intervalo."},
                {"execution_id": "e3", "score": "não-numérico", "rationale": "Formato inválido."},
            ]
        )
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        result = GeminiJudgeClient().judge_batch(
            [_batch_item("e1"), _batch_item("e2"), _batch_item("e3")]
        )

        assert "e1" in result
        assert "e2" not in result
        assert "e3" not in result

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_execution_id_alucinado_e_descartado_sem_afetar_os_demais(self, mock_client_class):
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = _gemini_batch_response(
            [
                {"execution_id": "e1", "score": 0.9, "rationale": "Ótimo."},
                {"execution_id": "id-que-nao-foi-enviado", "score": 0.5, "rationale": "Alucinação."},
            ]
        )
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        result = GeminiJudgeClient().judge_batch([_batch_item("e1")])

        assert set(result.keys()) == {"e1"}

    # --- T015-T016 (US3): falha do lote inteiro ---

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_levanta_excecao_em_erro_http_do_lote(self, mock_client_class):
        mock_response = MagicMock(status_code=403)
        mock_response.raise_for_status.side_effect = httpx.HTTPStatusError(
            "403", request=MagicMock(), response=mock_response
        )
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        with pytest.raises(Exception):
            GeminiJudgeClient().judge_batch([_batch_item("e1"), _batch_item("e2")])

    @patch("benchmarks.services.gemini_judge_client.time.sleep")
    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_429_persistente_no_lote_esgota_tentativas_e_propaga_erro(self, mock_client_class, mock_sleep):
        response_429 = MagicMock(status_code=429, headers={})
        response_429.raise_for_status.side_effect = httpx.HTTPStatusError(
            "429", request=MagicMock(), response=response_429
        )
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = response_429

        with pytest.raises(httpx.HTTPStatusError):
            GeminiJudgeClient().judge_batch([_batch_item("e1")])

        assert mock_client.post.call_count == 4  # 1 tentativa + 3 retries, igual a judge().

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_levanta_excecao_em_json_malformado_do_lote(self, mock_client_class):
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "isto não é JSON"}]}}]
        }
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        with pytest.raises(Exception):
            GeminiJudgeClient().judge_batch([_batch_item("e1")])

    @patch("benchmarks.services.gemini_judge_client.httpx.Client")
    def test_levanta_excecao_quando_json_valido_mas_nao_e_array(self, mock_client_class):
        """/speckit-clarify (022a): JSON válido mas em estrutura inesperada
        (objeto único em vez de array) — mesma regra de resposta ilegível,
        sem tentar extrair julgamento parcial."""
        mock_response = MagicMock(status_code=200)
        mock_response.json.return_value = _gemini_response()  # objeto único, não array.
        mock_response.raise_for_status.return_value = None
        mock_client = mock_client_class.return_value.__enter__.return_value
        mock_client.post.return_value = mock_response

        with pytest.raises(Exception):
            GeminiJudgeClient().judge_batch([_batch_item("e1")])
