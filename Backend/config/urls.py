
from django.contrib import admin
from django.urls import path,include

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/v1/hardware-profiles/", include("hardware_profiles.urls")),
    path("api/v1/benchmarks/", include("benchmarks.urls")),
   
]