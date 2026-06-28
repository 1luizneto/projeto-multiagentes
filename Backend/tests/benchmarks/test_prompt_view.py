from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from benchmarks.models import BenchmarkConfig, TextPrompt
from benchmarks.views import TextPromptViewSet

class TextPromptAPITestCase(APITestCase):

    def setUp(self):
        # Create a test benchmark
        self.benchmark = BenchmarkConfig.objects.create(nome="Test Benchmark")
        
        # Create an initial prompt linked to the benchmark
        self.prompt = TextPrompt.objects.create(
            rotulo="prompt_01",
            texto="Initial test context.",
            resposta_esperada="Expected ground-truth.",
            configuracao=self.benchmark
        )
        
        # Define URLs using the Router naming pattern with namespaces
        self.list_create_url = reverse(
            'prompts:prompt-list', 
            kwargs={'benchmark_pk': self.benchmark.pk}
        )
        self.detail_update_delete_url = reverse(
            'prompts:prompt-detail', 
            kwargs={'benchmark_pk': self.benchmark.pk, 'pk': self.prompt.pk}
        )

    # --- SUCCESS CASES ---

    def test_list_prompts_successfully(self):
        """Ensure API returns the list of prompts for a specific benchmark."""
        response = self.client.get(self.list_create_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]['rotulo'], self.prompt.rotulo)

    def test_create_complete_prompt_successfully(self):
        """Ensure it's possible to create a prompt with all fields filled."""
        payload = {
            "rotulo": "prompt_02",
            "texto": "New context to be evaluated.",
            "resposta_esperada": "New expected response."
        }
        response = self.client.post(self.list_create_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(TextPrompt.objects.count(), 2)
        
        # Verify it was automatically linked to the correct benchmark from URL
        new_prompt = TextPrompt.objects.get(rotulo="prompt_02")
        self.assertEqual(new_prompt.configuracao, self.benchmark)

    def test_create_prompt_without_expected_response_successfully(self):
        """Ensure expected response (ground-truth) is optional."""
        payload = {
            "rotulo": "prompt_optional",
            "texto": "Test text without ground-truth."
            # resposta_esperada omitted intentionally
        }
        response = self.client.post(self.list_create_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        
        new_prompt = TextPrompt.objects.get(rotulo="prompt_optional")
        self.assertIsNone(new_prompt.resposta_esperada)

    def test_update_prompt_successfully(self):
        """Ensure it's possible to edit an existing prompt's information."""
        payload = {
            "rotulo": "prompt_01_modified",
            "texto": "Modified text.",
            "resposta_esperada": "Modified ground-truth."
        }
        response = self.client.put(self.detail_update_delete_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.prompt.refresh_from_db()
        self.assertEqual(self.prompt.rotulo, "prompt_01_modified")

    def test_delete_prompt_successfully(self):
        """Ensure it's possible to delete an existing prompt."""
        response = self.client.delete(self.detail_update_delete_url)
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(TextPrompt.objects.count(), 0)

    def test_partial_update_prompt_successfully(self):
        """Ensure it's possible to partially update a prompt using PATCH."""
        payload = {
            "texto": "Partially updated text."
        }
        response = self.client.patch(self.detail_update_delete_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.prompt.refresh_from_db()
        self.assertEqual(self.prompt.texto, "Partially updated text.")
        # Verify other fields remain unchanged
        self.assertEqual(self.prompt.rotulo, "prompt_01")

    # --- FAILURE CASES ---

    def test_create_prompt_missing_required_fields_returns_error(self):
        """Ensure sending empty data for required fields fails."""
        payload = {
            "rotulo": "",  # Required
            "texto": ""    # Required
        }
        response = self.client.post(self.list_create_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('rotulo', response.data)
        self.assertIn('texto', response.data)

    def test_create_prompt_for_nonexistent_benchmark_returns_404(self):
        """Ensure trying to add a prompt to a non-existent benchmark returns 404."""
        invalid_url = reverse('prompts:prompt-list', kwargs={'benchmark_pk': 9999})
        payload = {
            "rotulo": "ghost_prompt",
            "texto": "Should not be saved."
        }
        response = self.client.post(invalid_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_nonexistent_prompt_returns_404(self):
        """Ensure requesting details of a non-existent prompt ID fails."""
        invalid_detail_url = reverse(
            'prompts:prompt-detail', 
            kwargs={'benchmark_pk': self.benchmark.pk, 'pk': 9999}
        )
        response = self.client.get(invalid_detail_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_update_nonexistent_prompt_returns_404(self):
        """Ensure updating a non-existent prompt returns 404."""
        invalid_url = reverse(
            'prompts:prompt-detail', 
            kwargs={'benchmark_pk': self.benchmark.pk, 'pk': 9999}
        )
        payload = {
            "rotulo": "updated_ghost",
            "texto": "This should fail."
        }
        response = self.client.put(invalid_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_nonexistent_prompt_returns_404(self):
        """Ensure deleting a non-existent prompt returns 404."""
        invalid_url = reverse(
            'prompts:prompt-detail', 
            kwargs={'benchmark_pk': self.benchmark.pk, 'pk': 9999}
        )
        response = self.client.delete(invalid_url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


    def test_create_prompt_with_invalid_data_types_returns_error(self):
        """Ensure sending invalid data types returns validation error."""
        payload = {
            "rotulo": 123,  # Should be string
            "texto": None   # Should be string
        }
        response = self.client.post(self.list_create_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_get_prompts_from_wrong_benchmark_returns_empty_list(self):
        """Ensure requesting prompts from a benchmark with no prompts returns empty list."""
        new_benchmark = BenchmarkConfig.objects.create(nome="Empty Benchmark")
        url = reverse('prompts:prompt-list', kwargs={'benchmark_pk': new_benchmark.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_update_prompt_with_missing_required_fields_returns_error(self):
        """Ensure updating a prompt with empty required fields fails."""
        payload = {
            "rotulo": "",  # Required field cannot be empty
            "texto": "Text is okay"
        }
        response = self.client.put(self.detail_update_delete_url, data=payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('rotulo', response.data)