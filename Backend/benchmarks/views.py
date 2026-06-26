from django.shortcuts import render
from django.http import JsonResponse
from django.views.generic import ListView, DetailView, CreateView, DeleteView, UpdateView
from django.urls import reverse_lazy
from .models import TextPrompt



class TextPromptListView(ListView):
    model = TextPrompt
    template_name = 'textprompt_list.html'
    context_object_name = 'prompts'


class TextPromptDetailView(DetailView):
    model = TextPrompt
    template_name = 'textprompt_detail.html'
    context_object_name = 'prompt'


class TextPromptCreateView(CreateView):
    model = TextPrompt
    fields = ['rotulo', 'texto', 'resposta_esperada', 'configuracao']
    template_name = 'textprompt_form.html'
    success_url = reverse_lazy('prompts:textprompt_list')


class TextPromptUpdateView(UpdateView):
    model = TextPrompt
    fields = ['rotulo', 'texto', 'resposta_esperada', 'configuracao']
    template_name = 'textprompt_form.html'
    success_url = reverse_lazy('textprompt_list')


class TextPromptDeleteView(DeleteView):
    model = TextPrompt
    template_name = 'textprompt_confirm_delete.html'
    success_url = reverse_lazy('prompt:textprompt_list')