"""Opt-in masking of field values in the Django admin.

See features/admin-masking/adr/0001-opt-in-admin-masking.md. This module is not
imported by ``encrypted_model_fields`` itself, so projects without
``django.contrib.admin`` are unaffected.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import TYPE_CHECKING, Any

from django.contrib import admin
from django.core import checks
from django.core.exceptions import FieldDoesNotExist
from django.http import HttpRequest

if TYPE_CHECKING:
    # The mixin is only used with ModelAdmin; type checkers see it as the base.
    _AdminBase = admin.ModelAdmin[Any]
else:
    _AdminBase = object

__all__ = ["MASK", "MaskedFieldsAdminMixin", "mask"]

#: The text that replaces the hidden part of a value. Its length never depends on the value.
MASK = "****"


def _valid_visible(visible: Any) -> bool:
    return isinstance(visible, int) and not isinstance(visible, bool) and visible >= 0


def mask(value: Any, visible: int = 4) -> Any:
    """Mask a value, leaving its last ``visible`` characters readable.

    Args:
        value: The value to mask; non-text values are masked as ``str(value)``.
        visible: How many trailing characters to leave visible (0 masks everything).

    Returns:
        ``"****"`` followed by the last ``visible`` characters, or ``"****"`` alone
        when the value has ``visible`` characters or fewer. ``None`` and ``""`` are
        returned unchanged.

    Raises:
        ValueError: If ``visible`` is not a non-negative integer.
    """
    if not _valid_visible(visible):
        raise ValueError(f"visible must be a non-negative integer, not {visible!r}.")
    if value is None or value == "":
        return value
    text = str(value)
    if visible == 0 or len(text) <= visible:
        return MASK
    return MASK + text[-visible:]


class MaskedFieldsAdminMixin(_AdminBase):
    """Mask chosen fields in a ``ModelAdmin``'s change list and change form.

    Put it before ``admin.ModelAdmin`` in the bases and set ``masked_fields`` to a
    dict of model field name to the number of characters left visible. For a user
    without :meth:`can_view_unmasked`, a masked field shows :func:`mask` of its value
    in ``list_display`` and is read-only and masked in the change form. The add form
    is not masked: it has no stored value to hide.

    The overridden ``ModelAdmin`` methods return ``Any``: they return display callables
    where Django accepts them, which django-stubs' string-only types do not allow.
    """

    masked_fields: Mapping[str, int] = {}

    def can_view_unmasked(self, request: HttpRequest, field_name: str) -> bool:
        """Return whether ``request.user`` may see and edit ``field_name`` in full.

        Override to allow chosen users, for example with ``request.user.has_perm()``.
        """
        return False

    # Which fields are masked, and their display callables.

    def _masked_names(self, request: HttpRequest) -> list[str]:
        return [name for name in self.masked_fields if not self.can_view_unmasked(request, name)]

    def _masked_display(self, name: str) -> Callable[[Any], Any]:
        """Return the display callable for ``name``; the same object every time."""
        displays: dict[str, Callable[[Any], Any]] = self.__dict__.setdefault("_masked_displays", {})
        if name not in displays:
            field = self.model._meta.get_field(name)
            visible = self.masked_fields[name]

            def display(obj: Any) -> Any:
                value = field.value_from_object(obj)
                if value is None or value == "":
                    return None  # The admin shows empty_value_display.
                return mask(value, visible)

            # The name gives the column and row their usual CSS classes and help text.
            display.__name__ = display.__qualname__ = name
            displays[name] = admin.display(description=field.verbose_name)(display)
        return displays[name]

    def _replace_names(self, items: Sequence[Any], names: list[str]) -> list[Any]:
        """Replace masked names in a fields list (lines may be tuples) with callables."""
        replaced: list[Any] = []
        for item in items:
            if isinstance(item, (list, tuple)):
                replaced.append(tuple(self._replace_names(item, names)))
            elif isinstance(item, str) and item in names:
                replaced.append(self._masked_display(item))
            else:
                replaced.append(item)
        return replaced

    def _form_masked_names(self, request: HttpRequest, obj: Any) -> list[str]:
        return [] if obj is None else self._masked_names(request)

    # Change list.

    def get_list_display(self, request: HttpRequest) -> Any:
        list_display = super().get_list_display(request)
        return self._replace_names(list_display, self._masked_names(request))

    def get_list_display_links(self, request: HttpRequest, list_display: Any) -> Any:
        links = super().get_list_display_links(request, list_display)
        if not links:
            return links
        return self._replace_names(links, self._masked_names(request))

    # Change form.

    def get_exclude(self, request: HttpRequest, obj: Any = None) -> Any:
        excluded = super().get_exclude(request, obj)
        names = self._form_masked_names(request, obj)
        if not names:
            return excluded
        if excluded is None:
            # ModelAdmin.get_form() uses the form's Meta.exclude only when get_exclude()
            # returns None, so keep it.
            excluded = getattr(getattr(self.form, "_meta", None), "exclude", None)
        excluded = list(excluded or [])
        return excluded + [name for name in names if name not in excluded]

    def get_readonly_fields(self, request: HttpRequest, obj: Any = None) -> Any:
        readonly: list[Any] | Sequence[Any] = super().get_readonly_fields(request, obj)
        names = self._form_masked_names(request, obj)
        if not names:
            return readonly
        readonly = self._replace_names(readonly, names)
        for name in names:
            display = self._masked_display(name)
            if display not in readonly and self.model._meta.get_field(name).editable:
                readonly.append(display)
        return readonly

    def get_fields(self, request: HttpRequest, obj: Any = None) -> Any:
        fields: list[Any] | Sequence[Any] = super().get_fields(request, obj)
        names = self._form_masked_names(request, obj)
        if not names:
            return fields
        if self.fields:
            return self._replace_names(fields, names)
        # The default fields are the form's fields followed by the read-only ones, so a
        # masked field would move to the end; put it back in model field order.
        order = {field.name: index for index, field in enumerate(self.model._meta.fields)}
        # Zero-argument super() fails inside a comprehension before Python 3.12.
        declared_readonly = super().get_readonly_fields(request, obj)
        moved = {self._masked_display(name) for name in names if name not in declared_readonly}
        fields = [field for field in fields if field not in moved]
        for display in sorted(moved, key=lambda d: order[d.__name__]):
            later = (
                i
                for i, field in enumerate(fields)
                if isinstance(field, str) and order.get(field, -1) > order[display.__name__]
            )
            position = next(later, len(fields))
            fields.insert(position, display)
        return fields

    def get_fieldsets(self, request: HttpRequest, obj: Any = None) -> Any:
        fieldsets = super().get_fieldsets(request, obj)
        names = self._form_masked_names(request, obj)
        if not names or not self.fieldsets:
            return fieldsets  # Default fieldsets come from get_fields().
        return [
            (title, {**options, "fields": self._replace_names(options["fields"], names)})
            for title, options in fieldsets
        ]

    # Checks.

    def check(self, **kwargs: Any) -> list[checks.CheckMessage]:
        return [*super().check(**kwargs), *self._check_masked_fields()]

    def _check_masked_fields(self) -> list[checks.CheckMessage]:
        def error(msg: str) -> checks.Error:
            return checks.Error(msg, obj=self.__class__, id="encrypted_model_fields.E004")

        if not isinstance(self.masked_fields, Mapping):
            return [error("masked_fields must be a dict of field name to visible characters.")]
        errors: list[checks.CheckMessage] = []
        filtered = {
            item if isinstance(item, str) else item[0] for item in self.list_filter if isinstance(item, (str, tuple))
        }
        for name, visible in self.masked_fields.items():
            try:
                field = self.model._meta.get_field(name)
            except FieldDoesNotExist:
                label = self.model._meta.label
                errors.append(error(f"masked_fields refers to '{name}', which is not a field of {label}."))
                continue
            if not field.concrete or field.is_relation:
                errors.append(error(f"masked_fields refers to '{name}', which is not a concrete, non-relation field."))
            if not _valid_visible(visible):
                errors.append(error(f"masked_fields['{name}'] must be a non-negative integer, not {visible!r}."))
            if name in self.list_editable:
                errors.append(error(f"'{name}' is masked, so it cannot be in list_editable."))
            if name in filtered:
                errors.append(error(f"'{name}' is masked, so it cannot be in list_filter, which shows its values."))
        return errors
