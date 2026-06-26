from django.urls import path

from .views import HardwareProfileListCreateView, HostInfoView

urlpatterns = [
    path("", HardwareProfileListCreateView.as_view(), name="hardware-profile-list-create"),
    path("host-info/", HostInfoView.as_view(), name="host-info"),
]
