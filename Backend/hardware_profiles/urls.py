from django.urls import path

from .views import HardwareProfileDetailView, HardwareProfileListCreateView, HostInfoView

urlpatterns = [
    path("", HardwareProfileListCreateView.as_view(), name="hardware-profile-list-create"),
    path("<int:pk>/", HardwareProfileDetailView.as_view(), name="hardware-profile-detail"),
    path("host-info/", HostInfoView.as_view(), name="host-info"),
]
