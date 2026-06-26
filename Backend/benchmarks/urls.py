from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

app_name = "prompts"

# Utilizando roteadores para gerar automaticamente os caminhos padrão do CRUD
router = DefaultRouter()
# A rota exige o ID do benchmark pai para encapsular as ações de seus respectivos prompts
router.register(r'benchmark/(?P<benchmark_pk>\d+)/prompts', views.TextPromptViewSet, basename='prompt')

urlpatterns = [
    path('', include(router.urls)),
]