from rest_framework.test import APITestCase
from benchmarks.models import BenchmarkConfig, TextPrompt
from benchmarks.serializers import TextPromptSerializer

class TextPromptSerializerTestCase(APITestCase):

    def setUp(self):
        self.benchmark = BenchmarkConfig.objects.create(nome="Benchmark de NLP")
        self.prompt = TextPrompt.objects.create(
            rotulo="prompt_01",
            texto="Original context",
            resposta_esperada="Original response",
            configuracao=self.benchmark
        )

    def test_serializer_outputs_correct_data(self):
        """Ensures the serializer correctly transforms the database object into a Python dict."""
        serializer = TextPromptSerializer(instance=self.prompt)
        expected_data = {
            'id': self.prompt.id,
            'rotulo': 'prompt_01',
            'texto': 'Original context',
            'resposta_esperada': 'Original response',
            'configuracao': self.benchmark.id
        }
        self.assertDictEqual(serializer.data, expected_data)

    def test_configuracao_field_is_read_only(self):
        """Ensures users cannot inject or alter the benchmark foreign key via serializer payload."""
        another_benchmark = BenchmarkConfig.objects.create(nome="Another Benchmark")
        payload = {
            "rotulo": "new_prompt",
            "texto": "Some text",
            "configuracao": another_benchmark.id
        }
        serializer = TextPromptSerializer(data=payload)
        self.assertTrue(serializer.is_valid())
        self.assertNotIn('configuracao', serializer.validated_data)

    def test_serializer_validation_fails_with_invalid_data(self):
        """Ensures validation errors are triggered when required data is missing."""
        invalid_payload = {
            "rotulo": "",
            "texto": ""
        }
        serializer = TextPromptSerializer(data=invalid_payload)
        self.assertFalse(serializer.is_valid())
        self.assertIn('rotulo', serializer.errors)
        self.assertIn('texto', serializer.errors)