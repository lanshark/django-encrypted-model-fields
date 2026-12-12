from django.urls import path

from .admin import masking_site

urlpatterns = [path("masking-admin/", masking_site.urls)]
