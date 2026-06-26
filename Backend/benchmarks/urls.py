from django.urls import path
from . import views

app_name = "prompts"
urlpatterns = [
    path("", views.TextPromptListView.as_view(), name='textprompt_list'),
    path('<int:pk>/', views.TextPromptDetailView.as_view(), name='textprompt_detail'),
    path('novo/', views.TextPromptCreateView.as_view(), name='textprompt_create'),
    path('<int:pk>/editar/', views.TextPromptUpdateView.as_view(), name='textprompt_update'),
    path('<int:pk>/excluir/', views.TextPromptDeleteView.as_view(), name='textprompt_delete'),

]