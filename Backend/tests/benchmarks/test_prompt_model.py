from django.test import TestCase
from django.core.exceptions import ValidationError
from benchmarks.models import BenchmarkConfig, TextPrompt

class TextPromptModelTestCase(TestCase):

    def setUp(self):
        self.benchmark = BenchmarkConfig.objects.create(nome="Benchmark de Performance")

    def test_model_creates_prompt_successfully(self):
        """Ensures the model persists data properly when valid fields are provided."""
        prompt = TextPrompt.objects.create(
            rotulo="prompt_system_v1",
            texto="Act as a virtual assistant.",
            resposta_esperada="Understood.",
            configuracao=self.benchmark
        )
        self.assertEqual(TextPrompt.objects.count(), 1)
        self.assertEqual(prompt.rotulo, "prompt_system_v1")
        self.assertEqual(prompt.configuracao, self.benchmark)

    def test_str_method_returns_rotulo(self):
        """Ensures the string representation of the object is its label (rotulo)."""
        prompt = TextPrompt.objects.create(
            rotulo="custom_label",
            texto="Standard text",
            configuracao=self.benchmark
        )
        self.assertEqual(str(prompt), "custom_label")

    def test_expected_response_can_be_blank_or_null(self):
        """Confirms the business rule that the ground-truth field is optional."""
        prompt = TextPrompt.objects.create(
            rotulo="no_ground_truth",
            texto="Evaluation context only.",
            configuracao=self.benchmark
        )
        self.assertIsNone(prompt.resposta_esperada)

    def test_required_fields_validation(self):
        """Ensures Django validation rejects instances with empty label or text."""
        invalid_prompt = TextPrompt(
            rotulo="",
            texto="Test text",
            configuracao=self.benchmark
        )
        with self.assertRaises(ValidationError):
            invalid_prompt.full_clean()