import uuid

from django.db import IntegrityError
from django.db.models import ProtectedError, Q
from rest_framework import viewsets
from rest_framework.exceptions import APIException, ValidationError

from config.camel import to_camel


class Conflict(APIException):
    status_code = 409
    default_detail = "This record is in use and cannot be removed."
    default_code = "conflict"


def get_param(request, name):
    """Read a value given in snake_case from the query string (camelCase there) or the JSON body."""
    v = request.query_params.get(to_camel(name)) or request.query_params.get(name)
    if v is None and hasattr(request.data, "get"):
        v = request.data.get(name)
    return v


def parse_uuid(value, label="id"):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        raise ValidationError({label: "A valid id is required."})


class TenantModelViewSet(viewsets.ModelViewSet):
    """CRUD for one school-owned model. The base queryset always goes through the tenant-filtered manager."""
    model = None
    pagination_class = None
    search_fields = ()
    ordering = ()
    duplicate_message = "A record with the same unique value already exists."
    in_use_message = "This record is in use by other records and cannot be removed."

    def base_queryset(self):
        return self.model.objects.all()

    def get_queryset(self):
        qs = self.base_queryset()
        s = self.request.query_params.get("search", "").strip()
        if s and self.search_fields:
            q = Q()
            for f in self.search_fields:
                q |= Q(**{f + "__icontains": s})
            qs = qs.filter(q)
        return qs.order_by(*self.ordering) if self.ordering else qs

    def perform_create(self, serializer):
        try:
            serializer.save()
        except IntegrityError:
            raise ValidationError({"detail": self.duplicate_message})

    def perform_update(self, serializer):
        try:
            serializer.save()
        except IntegrityError:
            raise ValidationError({"detail": self.duplicate_message})

    def check_delete(self, instance):
        """Override to block deletion with a friendly message."""

    def perform_destroy(self, instance):
        self.check_delete(instance)
        try:
            instance.delete()
        except ProtectedError:
            raise Conflict(self.in_use_message)
