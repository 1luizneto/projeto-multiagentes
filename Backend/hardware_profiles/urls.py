from django.urls import path

from .views import HardwareProfileListCreateView

urlpatterns = [
    path("", HardwareProfileListCreateView.as_view(), name="hardware-profile-list-create"),
]
