from django.test import TestCase

# Create your tests here.
from django.test import TestCase
from .models import ResourceUsageSample
from .services import calcular_metricas, extrair_campos_brutos, registrar_repeticao, ResourceSampler, medir_recursos_durante, registrar_amostragem_recursos, obter_tamanho_em_disco_do_modelo
import time

from unittest.mock import MagicMock, patch

from django.test import TestCase

from .services import (
    ResourceSampler,
    ResultadoAmostragem,
    AmostraRecurso,
    calcular_metricas,
    extrair_campos_brutos,
    medir_recursos_durante,
    registrar_amostragem_recursos,
    registrar_repeticao,
    _ler_clock_e_temperatura,
)
from .models import ResourceUsageSample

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
 


class LerClockETemperaturaTests(TestCase):
    """
    Critério de aceite: clock e/ou temperatura são amostrados quando
    disponíveis na plataforma, sem quebrar quando não estão (ex: Windows
    não tem psutil.sensors_temperatures()).
    """
 
    def test_nao_lanca_excecao_independente_da_plataforma(self):
        cpu_freq_mhz, temperature_celsius = _ler_clock_e_temperatura()
        # não afirmamos o valor (depende da máquina/SO rodando o teste),
        # só que a chamada nunca quebra e sempre devolve uma tupla de 2.
        self.assertTrue(cpu_freq_mhz is None or isinstance(cpu_freq_mhz, float))
        self.assertTrue(temperature_celsius is None or isinstance(temperature_celsius, float))
 
 
class DetectarThrottlingTests(TestCase):
    """
    Critério de aceite: é possível sinalizar amostras suspeitas de
    throttling (queda de clock e/ou temperatura alta).
    """
 
    @patch("ollama_metrics.services.psutil.cpu_freq")
    def test_detecta_queda_de_clock(self, mock_cpu_freq):
        mock_cpu_freq.return_value = MagicMock(max=3000.0)
 
        # 50% do clock máximo nominal -> abaixo do threshold de 70%
        suspeito, motivo = ResourceSampler._detectar_throttling(
            min_cpu_freq_mhz=1500.0, max_temperature_celsius=None
        )
 
        self.assertTrue(suspeito)
        self.assertIn("queda_de_clock", motivo)
        self.assertNotIn("temperatura_alta", motivo)
 
    @patch("ollama_metrics.services.psutil.cpu_freq")
    def test_detecta_temperatura_alta(self, mock_cpu_freq):
        mock_cpu_freq.return_value = MagicMock(max=3000.0)
 
        suspeito, motivo = ResourceSampler._detectar_throttling(
            min_cpu_freq_mhz=2900.0, max_temperature_celsius=90.0
        )
 
        self.assertTrue(suspeito)
        self.assertIn("temperatura_alta", motivo)
        self.assertNotIn("queda_de_clock", motivo)
 
    @patch("ollama_metrics.services.psutil.cpu_freq")
    def test_detecta_ambos_os_motivos_juntos(self, mock_cpu_freq):
        mock_cpu_freq.return_value = MagicMock(max=3000.0)
 
        suspeito, motivo = ResourceSampler._detectar_throttling(
            min_cpu_freq_mhz=1000.0, max_temperature_celsius=95.0
        )
 
        self.assertTrue(suspeito)
        self.assertIn("queda_de_clock", motivo)
        self.assertIn("temperatura_alta", motivo)
 
    @patch("ollama_metrics.services.psutil.cpu_freq")
    def test_nao_sinaliza_throttling_quando_tudo_normal(self, mock_cpu_freq):
        mock_cpu_freq.return_value = MagicMock(max=3000.0)
 
        suspeito, motivo = ResourceSampler._detectar_throttling(
            min_cpu_freq_mhz=2950.0, max_temperature_celsius=60.0
        )
 
        self.assertFalse(suspeito)
        self.assertEqual(motivo, "")
 
    @patch("ollama_metrics.services.psutil.cpu_freq")
    def test_nao_quebra_quando_clock_maximo_nominal_indisponivel(self, mock_cpu_freq):
        mock_cpu_freq.return_value = None  # plataforma sem suporte
 
        suspeito, motivo = ResourceSampler._detectar_throttling(
            min_cpu_freq_mhz=1000.0, max_temperature_celsius=None
        )
 
        # sem clock nominal de referência, não dá pra afirmar queda de clock
        self.assertFalse(suspeito)
        self.assertEqual(motivo, "")
 
 
class ResourceSamplerClockETemperaturaTests(TestCase):
    def test_stop_calcula_agregados_de_clock_e_temperatura(self):
        sampler = ResourceSampler(interval_seconds=0.05)
        sampler._samples = [
            AmostraRecurso(timestamp=1.0, cpu_percent=10.0, ram_mb=100.0, cpu_freq_mhz=3000.0, temperature_celsius=60.0),
            AmostraRecurso(timestamp=1.05, cpu_percent=50.0, ram_mb=300.0, cpu_freq_mhz=1200.0, temperature_celsius=90.0),
            AmostraRecurso(timestamp=1.10, cpu_percent=30.0, ram_mb=200.0, cpu_freq_mhz=2800.0, temperature_celsius=70.0),
        ]
        sampler._sampling_method = ResourceUsageSample.SamplingMethod.PSUTIL_HOST
        sampler._stop_event.set()
 
        with patch("ollama_metrics.services.psutil.cpu_freq") as mock_cpu_freq:
            mock_cpu_freq.return_value = MagicMock(max=3000.0)
            resultado = sampler.stop()
 
        self.assertEqual(resultado.min_cpu_freq_mhz, 1200.0)
        self.assertAlmostEqual(resultado.avg_cpu_freq_mhz, (3000.0 + 1200.0 + 2800.0) / 3, places=2)
        self.assertEqual(resultado.max_temperature_celsius, 90.0)
        self.assertAlmostEqual(resultado.avg_temperature_celsius, (60.0 + 90.0 + 70.0) / 3, places=2)
 
        # clock caiu bem abaixo de 70% do máximo (1200 < 2100) e temp bateu 90°C -> os dois motivos
        self.assertTrue(resultado.throttling_suspected)
        self.assertIn("queda_de_clock", resultado.throttling_reason)
        self.assertIn("temperatura_alta", resultado.throttling_reason)
 
    def test_stop_sem_amostras_de_clock_ou_temperatura_nao_quebra(self):
        sampler = ResourceSampler(interval_seconds=0.05)
        sampler._samples = [
            AmostraRecurso(timestamp=1.0, cpu_percent=10.0, ram_mb=100.0),  # sem clock/temp
        ]
        sampler._sampling_method = ResourceUsageSample.SamplingMethod.PSUTIL_HOST
        sampler._stop_event.set()
 
        resultado = sampler.stop()
 
        self.assertIsNone(resultado.avg_cpu_freq_mhz)
        self.assertIsNone(resultado.min_cpu_freq_mhz)
        self.assertIsNone(resultado.avg_temperature_celsius)
        self.assertIsNone(resultado.max_temperature_celsius)
        self.assertFalse(resultado.throttling_suspected)
 
 
class RegistrarAmostragemComThrottlingTests(TestCase):
    def test_persiste_clock_temperatura_e_flag_de_throttling(self):
        resultado = ResultadoAmostragem(
            peak_ram_mb=512.0,
            avg_cpu_percent=45.5,
            sample_count=10,
            sampling_method=ResourceUsageSample.SamplingMethod.PSUTIL_HOST,
            samples=[],
            avg_cpu_freq_mhz=2000.0,
            min_cpu_freq_mhz=1200.0,
            avg_temperature_celsius=75.0,
            max_temperature_celsius=92.0,
            throttling_suspected=True,
            throttling_reason="queda_de_clock,temperatura_alta",
        )
 
        sample = registrar_amostragem_recursos(
            resultado,
            execution_id="exec-throttle-1",
            model_name="llama3:8b",
            repetition_number=1,
        )
 
        self.assertEqual(sample.min_cpu_freq_mhz, 1200.0)
        self.assertEqual(sample.max_temperature_celsius, 92.0)
        self.assertTrue(sample.throttling_suspected)
        self.assertEqual(sample.throttling_reason, "queda_de_clock,temperatura_alta")
 
    def test_persiste_sem_throttling_quando_resultado_nao_indica(self):
        resultado = ResultadoAmostragem(
            peak_ram_mb=256.0,
            avg_cpu_percent=20.0,
            sample_count=5,
            sampling_method=ResourceUsageSample.SamplingMethod.PSUTIL_HOST,
            samples=[],
            throttling_suspected=False,
            throttling_reason="",
        )
 
        sample = registrar_amostragem_recursos(
            resultado, execution_id="exec-normal-1", model_name="phi3", repetition_number=1
        )
 
        self.assertFalse(sample.throttling_suspected)
        self.assertEqual(sample.throttling_reason, "")



    def test_persiste_texto_da_resposta_e_tamanho_em_disco(self):
        metric = registrar_repeticao(
            RESPOSTA_COMPLETA,
            "llama3:8b",
            1,
            generated_response_text="Resposta gerada pelo modelo.",
            model_disk_size_bytes=4_700_000_000,
        )
 
        self.assertEqual(metric.generated_response_text, "Resposta gerada pelo modelo.")
        self.assertEqual(metric.model_disk_size_bytes, 4_700_000_000)
 
    def test_valores_padrao_quando_nao_informados(self):
        metric = registrar_repeticao(RESPOSTA_COMPLETA, "llama3:8b", 1)
 
        self.assertEqual(metric.generated_response_text, "")
        self.assertIsNone(metric.model_disk_size_bytes)
 
    def test_persiste_resposta_vazia_sem_quebrar(self):
        metric = registrar_repeticao(
            RESPOSTA_COMPLETA, "llama3:8b", 1, generated_response_text=""
        )
 
        self.assertEqual(metric.generated_response_text, "")
 
 
class ObterTamanhoEmDiscoDoModeloTests(TestCase):
    def setUp(self):
        # limpa o cache em memória entre os testes, pra um teste não
        # "vazar" resultado pro outro
        from .services import _MODEL_DISK_SIZE_CACHE
 
        _MODEL_DISK_SIZE_CACHE.clear()
 
    def test_retorna_tamanho_quando_modelo_encontrado(self):
        ollama_service_mock = MagicMock()
        ollama_service_mock.list_models.return_value = [
            {"name": "llama3:8b", "size": 4_700_000_000},
            {"name": "phi3:mini", "size": 2_300_000_000},
        ]
 
        tamanho = obter_tamanho_em_disco_do_modelo(ollama_service_mock, "llama3:8b")
 
        self.assertEqual(tamanho, 4_700_000_000)
 
    def test_retorna_none_quando_modelo_nao_encontrado(self):
        ollama_service_mock = MagicMock()
        ollama_service_mock.list_models.return_value = [{"name": "outro-modelo", "size": 123}]
 
        tamanho = obter_tamanho_em_disco_do_modelo(ollama_service_mock, "modelo-que-nao-existe")
 
        self.assertIsNone(tamanho)
 
    def test_nao_quebra_quando_ollama_esta_indisponivel(self):
        ollama_service_mock = MagicMock()
        ollama_service_mock.list_models.side_effect = Exception("Ollama indisponível")
 
        tamanho = obter_tamanho_em_disco_do_modelo(ollama_service_mock, "llama3:8b")
 
        self.assertIsNone(tamanho)
 
    def test_usa_campo_model_quando_name_nao_existe_na_resposta(self):
        ollama_service_mock = MagicMock()
        ollama_service_mock.list_models.return_value = [{"model": "llama3:8b", "size": 999}]
 
        tamanho = obter_tamanho_em_disco_do_modelo(ollama_service_mock, "llama3:8b")
 
        self.assertEqual(tamanho, 999)
 
    def test_cacheia_resultado_e_nao_consulta_o_ollama_de_novo(self):
        ollama_service_mock = MagicMock()
        ollama_service_mock.list_models.return_value = [{"name": "mistral:7b", "size": 555}]
 
        primeiro = obter_tamanho_em_disco_do_modelo(ollama_service_mock, "mistral:7b")
        segundo = obter_tamanho_em_disco_do_modelo(ollama_service_mock, "mistral:7b")
 
        self.assertEqual(primeiro, 555)
        self.assertEqual(segundo, 555)
        ollama_service_mock.list_models.assert_called_once()
 

# =====================================================================
# RNF-01 -- Overhead do orquestrador (T003)
# =====================================================================

from .services import (
    OrchestratorOverheadSampler,
    ResultadoOverheadOrquestrador,
    medir_overhead_orquestrador_durante,
    registrar_amostragem_overhead_orquestrador,
    calcular_overhead_orquestrador_percentual,
)
from .models import OrchestratorOverheadSample


def psutil_error_para_teste():
    import psutil

    return psutil.Error("processo inacessivel (simulado)")


class OrchestratorOverheadSamplerTests(TestCase):
    """
    Ao contrario de ResourceSampler (US-15), aqui nao ha ambiguidade de
    alvo: e sempre o processo atual (psutil.Process(os.getpid())), que
    sempre existe durante o teste -- por isso nao precisamos tolerar
    "nenhuma fonte disponivel" como em ResourceSamplerTests.
    """

    def test_mede_o_processo_atual_sem_quebrar(self):
        sampler = OrchestratorOverheadSampler(interval_seconds=0.03)
        sampler.start()
        time.sleep(0.12)
        resultado = sampler.stop()

        self.assertGreater(resultado.sample_count, 0)
        self.assertIsNotNone(resultado.avg_cpu_percent)
        self.assertIsNotNone(resultado.peak_ram_mb)
        self.assertGreater(resultado.peak_ram_mb, 0)

    @patch("ollama_metrics.services.psutil.Process")
    def test_tolera_falha_ao_obter_o_processo_sem_quebrar(self, mock_process_cls):
        mock_process_cls.side_effect = psutil_error_para_teste()

        sampler = OrchestratorOverheadSampler(interval_seconds=0.03)
        sampler.start()
        time.sleep(0.05)
        resultado = sampler.stop()

        self.assertEqual(resultado.sample_count, 0)
        self.assertIsNone(resultado.avg_cpu_percent)
        self.assertIsNone(resultado.peak_ram_mb)

    def test_medir_overhead_orquestrador_durante_executa_a_funcao_e_retorna_amostragem(self):
        def tarefa_falsa():
            time.sleep(0.08)
            return {"ok": True}

        resultado_func, amostragem = medir_overhead_orquestrador_durante(
            tarefa_falsa, interval_seconds=0.02
        )

        self.assertEqual(resultado_func, {"ok": True})
        self.assertIsInstance(amostragem, ResultadoOverheadOrquestrador)

    def test_medir_overhead_orquestrador_durante_repropaga_excecao_da_funcao(self):
        def tarefa_com_erro():
            raise ValueError("falha simulada na inferencia")

        with self.assertRaises(ValueError):
            medir_overhead_orquestrador_durante(tarefa_com_erro, interval_seconds=0.02)

    def test_compoe_com_medir_recursos_durante_chamando_a_funcao_uma_unica_vez(self):
        """
        T008 compoe os dois samplers (container + orquestrador) ao redor da
        MESMA chamada de inferencia -- a funcao sob medicao deve ser
        chamada exatamente uma vez, nunca duas.
        """
        from .services import medir_recursos_durante

        chamadas = []

        def tarefa_falsa():
            chamadas.append(1)
            time.sleep(0.05)
            return {"ok": True}

        (resultado_func, amostragem_recursos), overhead = medir_overhead_orquestrador_durante(
            medir_recursos_durante, tarefa_falsa, interval_seconds=0.02
        )

        self.assertEqual(len(chamadas), 1)
        self.assertEqual(resultado_func, {"ok": True})
        self.assertIsInstance(overhead, ResultadoOverheadOrquestrador)


class RegistrarAmostragemOverheadOrquestradorTests(TestCase):
    def test_registra_amostra_associada_a_execution_id_e_repeticao(self):
        resultado = ResultadoOverheadOrquestrador(
            peak_ram_mb=42.3, avg_cpu_percent=1.8, sample_count=6
        )

        sample = registrar_amostragem_overhead_orquestrador(
            resultado, execution_id="exec-overhead-1", repetition_number=2
        )

        self.assertEqual(sample.execution_id, "exec-overhead-1")
        self.assertEqual(sample.repetition_number, 2)
        self.assertEqual(sample.peak_ram_mb, 42.3)
        self.assertEqual(sample.avg_cpu_percent, 1.8)

    def test_persiste_none_quando_amostragem_falhou_sem_quebrar(self):
        resultado = ResultadoOverheadOrquestrador(
            peak_ram_mb=None, avg_cpu_percent=None, sample_count=0
        )

        sample = registrar_amostragem_overhead_orquestrador(
            resultado, execution_id="exec-overhead-2", repetition_number=1
        )

        self.assertIsNone(sample.peak_ram_mb)
        self.assertIsNone(sample.avg_cpu_percent)
        self.assertEqual(sample.sample_count, 0)

    def test_cada_repeticao_gera_um_registro_proprio(self):
        resultado = ResultadoOverheadOrquestrador(
            peak_ram_mb=10.0, avg_cpu_percent=0.5, sample_count=3
        )

        registrar_amostragem_overhead_orquestrador(resultado, execution_id="exec-overhead-3", repetition_number=1)
        registrar_amostragem_overhead_orquestrador(resultado, execution_id="exec-overhead-3", repetition_number=2)

        self.assertEqual(
            OrchestratorOverheadSample.objects.filter(execution_id="exec-overhead-3").count(), 2
        )


class CalcularOverheadOrquestradorPercentualTests(TestCase):
    """FR-003/FR-004 e achado U1 do /speckit-analyze (hardware_profile=None)."""

    def test_calcula_percentuais_contra_orcamento_do_perfil(self):
        sample = OrchestratorOverheadSample(avg_cpu_percent=20.0, peak_ram_mb=100.0)
        perfil = MagicMock(vcpus=2, ram_mb=2000)

        resultado = calcular_overhead_orquestrador_percentual(sample, perfil, threshold_percent=5)

        self.assertAlmostEqual(resultado["cpu_budget_percent"], 10.0, places=2)
        self.assertAlmostEqual(resultado["ram_budget_percent"], 5.0, places=2)
        self.assertTrue(resultado["threshold_exceeded"])

    def test_nao_sinaliza_quando_dentro_do_limiar(self):
        sample = OrchestratorOverheadSample(avg_cpu_percent=2.0, peak_ram_mb=10.0)
        perfil = MagicMock(vcpus=2, ram_mb=2000)

        resultado = calcular_overhead_orquestrador_percentual(sample, perfil, threshold_percent=5)

        self.assertFalse(resultado["threshold_exceeded"])

    def test_retorna_none_quando_perfil_e_none(self):
        sample = OrchestratorOverheadSample(avg_cpu_percent=20.0, peak_ram_mb=100.0)

        resultado = calcular_overhead_orquestrador_percentual(sample, None, threshold_percent=5)

        self.assertIsNone(resultado["cpu_budget_percent"])
        self.assertIsNone(resultado["ram_budget_percent"])
        self.assertIsNone(resultado["threshold_exceeded"])

    def test_retorna_none_quando_amostra_e_none(self):
        perfil = MagicMock(vcpus=2, ram_mb=2000)

        resultado = calcular_overhead_orquestrador_percentual(None, perfil, threshold_percent=5)

        self.assertIsNone(resultado["cpu_budget_percent"])
        self.assertIsNone(resultado["ram_budget_percent"])
        self.assertIsNone(resultado["threshold_exceeded"])



from .services import agregar_overhead_orquestrador


class AgregarOverheadOrquestradorTests(TestCase):
    def test_agrega_media_de_cpu_e_pico_de_ram(self):
        samples = [
            OrchestratorOverheadSample(avg_cpu_percent=2.0, peak_ram_mb=40.0, sample_count=5),
            OrchestratorOverheadSample(avg_cpu_percent=4.0, peak_ram_mb=60.0, sample_count=7),
        ]
        perfil = MagicMock(vcpus=2, ram_mb=2000)

        bloco = agregar_overhead_orquestrador(samples, perfil)

        self.assertAlmostEqual(bloco["avg_cpu_percent"], 3.0, places=2)
        self.assertEqual(bloco["peak_ram_mb"], 60.0)
        self.assertEqual(bloco["sample_count"], 12)
        self.assertAlmostEqual(bloco["ram_budget_percent"], 3.0, places=2)
        self.assertFalse(bloco["threshold_exceeded"])

    def test_retorna_none_sem_amostras_uteis(self):
        self.assertIsNone(agregar_overhead_orquestrador([], MagicMock(vcpus=2, ram_mb=2000)))
        vazia = OrchestratorOverheadSample(avg_cpu_percent=None, peak_ram_mb=None, sample_count=0)
        self.assertIsNone(agregar_overhead_orquestrador([vazia], MagicMock(vcpus=2, ram_mb=2000)))

    def test_mantem_valores_brutos_quando_perfil_foi_excluido(self):
        samples = [OrchestratorOverheadSample(avg_cpu_percent=2.0, peak_ram_mb=40.0, sample_count=5)]

        bloco = agregar_overhead_orquestrador(samples, None)

        self.assertEqual(bloco["peak_ram_mb"], 40.0)
        self.assertIsNone(bloco["cpu_budget_percent"])
        self.assertIsNone(bloco["threshold_exceeded"])
