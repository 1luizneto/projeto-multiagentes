from django.db import models

# Create your models here.
class BenchmarkConfig(models.Model):
    nome = models.CharField(max_length=100)
    data_criacao = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nome
    
class TextPrompt(models.Model):
    rotulo = models.CharField(max_length=100, help_text="Identificador/rótulo do prompt")
    texto = models.TextField(help_text = "Contexto a ser avaliado")
    resposta_esperada = models.TextField(
        blank = True,
        null = True,
        help_text= "Ground-truth opicional para avaliação de qualidade"
        )
    configuracao = models.ForeignKey(
        BenchmarkConfig,
        on_delete=models.CASCADE,
        related_name='prompts',
        help_text='Vincula o prompt à configuracao do benchmark'
    )

    def __str__(self):
        return self.rotulo