from rest_framework.routers import DefaultRouter
from benchmarks.views import (
    BenchmarkViewSet,
    ConfigurationViewSet,
    ExecutionViewSet,
    PromptViewSet,
    SlmModelViewSet,
)

router = DefaultRouter()
router.register(r"benchmarks", BenchmarkViewSet, basename="benchmark")
router.register(r"modelos", SlmModelViewSet, basename="modelo")
router.register(r"execucoes", ExecutionViewSet, basename="execucao")
router.register(r"configuracoes", ConfigurationViewSet, basename="configuracao")
router.register(r"prompts", PromptViewSet, basename="prompt")

urlpatterns = router.urls