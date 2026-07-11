from django.test import TestCase

# Create your tests here.
from django.test import TestCase

from .services import calcular_metricas, extrair_campos_brutos, registrar_repeticao

RESPOSTA_COMPLETA = {
    "total_duration": 5_000_000_000,
    "load_duration": 1_000_000_000,
    "prompt_eval_count": 20,
    "eval_count": 100,
    "eval_duration": 3_000_000_000,
}

class ExtrairCamposBrutosTests(TestCase):
    def test_extrai_todos_os_campos_esperados(self):
        campos = extrair_campos_brutos(RESPOSTA_COMPLETA)
        self.assertEqual(campos["eval_count"], 100)
        self.assertEqual(campos["total_duration"], 5_000_000_000)

    def test_campos_ausentes_viram_none_sem_erro(self):
        campos = extrair_campos_brutos({"eval_count": 50})
        self.assertIsNone(campos["total_duration"])
        self.assertEqual(campos["eval_count"], 50)

    def test_resposta_none_nao_quebra(self):
        campos = extrair_campos_brutos(None)
        self.assertTrue(all(v is None for v in campos.values()))


class CalcularMetricasTests(TestCase):
    def test_calcula_tokens_por_segundo(self):
        campos = extrair_campos_brutos(RESPOSTA_COMPLETA)
        metricas = calcular_metricas(campos)
        # 100 tokens / 3 segundos
        self.assertAlmostEqual(metricas.tokens_per_second, 100 / 3, places=2)

    def test_calcula_ttft(self):
        campos = extrair_campos_brutos(RESPOSTA_COMPLETA)
        metricas = calcular_metricas(campos)
        # (5s - 3s) convertido pra ms = 2000ms
        self.assertAlmostEqual(metricas.ttft_ms, 2000, places=2)

    def test_nao_quebra_com_campos_totalmente_ausentes(self):
        campos = extrair_campos_brutos({})
        metricas = calcular_metricas(campos)
        self.assertIsNone(metricas.tokens_per_second)
        self.assertIsNone(metricas.ttft_ms)
        self.assertTrue(metricas.has_missing_fields)

    def test_nao_quebra_com_eval_duration_zero(self):
        campos = extrair_campos_brutos({**RESPOSTA_COMPLETA, "eval_duration": 0})
        metricas = calcular_metricas(campos)
        self.assertIsNone(metricas.tokens_per_second)

    def test_marca_missing_fields_quando_falta_um_campo(self):
        campos = extrair_campos_brutos({**RESPOSTA_COMPLETA, "load_duration": None})
        metricas = calcular_metricas(campos)
        self.assertTrue(metricas.has_missing_fields)


class RegistrarRepeticaoTests(TestCase):
    def test_registra_repeticao_individual_com_sucesso(self):
        metric = registrar_repeticao(RESPOSTA_COMPLETA, "llama3:8b", 1)
        self.assertEqual(metric.repetition_number, 1)
        self.assertEqual(metric.model_name, "llama3:8b")
        self.assertFalse(metric.has_missing_fields)
        self.assertIsNotNone(metric.tokens_per_second)

    def test_registra_repeticao_com_resposta_none_sem_quebrar(self):
        metric = registrar_repeticao(None, "llama3:8b", 1)
        self.assertTrue(metric.has_missing_fields)
        self.assertIsNone(metric.tokens_per_second)

    def test_duas_repeticoes_geram_dois_registros(self):
        registrar_repeticao(RESPOSTA_COMPLETA, "llama3:8b", 1)
        registrar_repeticao(RESPOSTA_COMPLETA, "llama3:8b", 2)
        from .models import OllamaMetric

        self.assertEqual(OllamaMetric.objects.filter(model_name="llama3:8b").count(), 2)