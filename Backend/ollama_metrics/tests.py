from django.test import TestCase

# Create your tests here.
from django.test import TestCase
from .models import ResourceUsageSample
from .services import calcular_metricas, extrair_campos_brutos, registrar_repeticao, ResourceSampler, medir_recursos_durante, registrar_amostragem_recursos
import time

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


class ResourceSamplerTests(TestCase):
    """
    Testes da US-15. Não temos garantia de que exista um processo/container
    chamado 'ollama' rodando na máquina de teste, então validamos o
    comportamento do sampler mesmo no cenário sem nenhuma fonte disponível
    (não deve quebrar) e simulamos amostras manualmente pra validar o
    cálculo de pico/média.
    """
 
    def test_nao_quebra_quando_nenhuma_fonte_disponivel(self):
        sampler = ResourceSampler(interval_seconds=0.05, container_ref="container-que-nao-existe")
        sampler.start()
        time.sleep(0.15)
        resultado = sampler.stop()
 
        # sem docker configurado corretamente e sem processo 'ollama' local,
        # o método deve cair para 'unavailable' sem lançar exceção
        self.assertIn(
            resultado.sampling_method,
            [
                ResourceUsageSample.SamplingMethod.UNAVAILABLE,
                ResourceUsageSample.SamplingMethod.PSUTIL_HOST,  # caso exista processo 'ollama' rodando na CI
            ],
        )
 
    def test_calcula_pico_e_media_a_partir_de_amostras_simuladas(self):
        sampler = ResourceSampler(interval_seconds=0.05)
        # injeta amostras manualmente, sem depender de docker/psutil reais
        from .services import AmostraRecurso
 
        sampler._samples = [
            AmostraRecurso(timestamp=1.0, cpu_percent=10.0, ram_mb=100.0),
            AmostraRecurso(timestamp=1.05, cpu_percent=50.0, ram_mb=300.0),  # pico de RAM
            AmostraRecurso(timestamp=1.10, cpu_percent=30.0, ram_mb=200.0),
        ]
        sampler._sampling_method = ResourceUsageSample.SamplingMethod.PSUTIL_HOST
        sampler._stop_event.set()  # loop nunca foi iniciado de verdade
 
        resultado = sampler.stop()
 
        self.assertEqual(resultado.peak_ram_mb, 300.0)
        self.assertAlmostEqual(resultado.avg_cpu_percent, 30.0, places=2)
        self.assertEqual(resultado.sample_count, 3)
 
    def test_medir_recursos_durante_executa_a_funcao_e_retorna_amostragem(self):
        def tarefa_falsa():
            time.sleep(0.1)
            return {"ok": True}
 
        resultado_func, amostragem = medir_recursos_durante(tarefa_falsa, interval_seconds=0.03)
 
        self.assertEqual(resultado_func, {"ok": True})
        self.assertIsNotNone(amostragem)
 
    def test_medir_recursos_durante_repropaga_excecao_da_funcao(self):
        def tarefa_com_erro():
            raise ValueError("falha simulada na inferência")
 
        with self.assertRaises(ValueError):
            medir_recursos_durante(tarefa_com_erro, interval_seconds=0.03)
 
 
class RegistrarAmostragemRecursosTests(TestCase):
    def test_registra_amostra_associada_a_celula_e_repeticao(self):
        from .services import ResultadoAmostragem
 
        resultado = ResultadoAmostragem(
            peak_ram_mb=512.0,
            avg_cpu_percent=45.5,
            sample_count=10,
            sampling_method=ResourceUsageSample.SamplingMethod.PSUTIL_HOST,
            samples=[],
        )
 
        sample = registrar_amostragem_recursos(
            resultado,
            execution_id="exec-123",
            model_name="llama3:8b",
            repetition_number=2,
        )
 
        self.assertEqual(sample.execution_id, "exec-123")
        self.assertEqual(sample.repetition_number, 2)
        self.assertEqual(sample.peak_ram_mb, 512.0)
        self.assertEqual(sample.avg_cpu_percent, 45.5)
 
    def test_cada_repeticao_gera_um_registro_proprio(self):
        from .services import ResultadoAmostragem
 
        resultado = ResultadoAmostragem(
            peak_ram_mb=100.0,
            avg_cpu_percent=20.0,
            sample_count=5,
            sampling_method=ResourceUsageSample.SamplingMethod.PSUTIL_HOST,
            samples=[],
        )
 
        registrar_amostragem_recursos(resultado, execution_id="exec-1", model_name="phi3", repetition_number=1)
        registrar_amostragem_recursos(resultado, execution_id="exec-1", model_name="phi3", repetition_number=2)
 
        self.assertEqual(ResourceUsageSample.objects.filter(execution_id="exec-1").count(), 2)
 