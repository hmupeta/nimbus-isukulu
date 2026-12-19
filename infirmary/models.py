from django.db import models

from tenancy.models import TenantModel


class Entry(TenantModel):
    """A student in the sick bay. Parents see the dates only; clinical notes are restricted (see Note)."""
    student = models.ForeignKey("students.Student", on_delete=models.PROTECT, related_name="infirmary_entries")
    admitted_on = models.DateField()
    discharged_on = models.DateField(null=True, blank=True)
    admitted_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    discharged_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)


class Note(TenantModel):
    """Append-only clinical note. A correction is a new note; nothing is edited or deleted."""
    entry = models.ForeignKey(Entry, on_delete=models.CASCADE, related_name="notes")
    text = models.TextField()
    written_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    written_at = models.DateTimeField(auto_now_add=True)
