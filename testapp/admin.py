from django.contrib import admin

from encrypted_model_fields.admin import MaskedFieldsAdminMixin

from . import models

# A separate site, so the masking tests don't depend on the default admin.
masking_site = admin.AdminSite(name="masking")


class MaskedSearchModelAdmin(MaskedFieldsAdminMixin, admin.ModelAdmin):
    list_display = ["email", "code", "number"]
    masked_fields = {"email": 4, "code": 0}


masking_site.register(models.SearchModel, MaskedSearchModelAdmin)
