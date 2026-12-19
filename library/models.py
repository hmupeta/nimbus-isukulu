from django.db import models

from tenancy.models import TenantModel


class LibrarySettings(TenantModel):
    loan_days = models.IntegerField(default=14)
    fine_per_day = models.DecimalField(max_digits=8, decimal_places=2, default=2)
    max_fine = models.DecimalField(max_digits=10, decimal_places=2, default=100)
    max_loans = models.IntegerField(default=3)


class Book(TenantModel):
    title = models.CharField(max_length=200)
    author = models.CharField(max_length=150, blank=True)
    isbn = models.CharField(max_length=20, blank=True)
    category = models.CharField(max_length=80, blank=True)
    copies = models.IntegerField(default=1)
    active = models.BooleanField(default=True)


class Loan(TenantModel):
    class FineStatus(models.TextChoices):
        NONE = "NONE"
        OUTSTANDING = "OUTSTANDING"    # no current invoice yet; the bursar sees it
        POSTED = "POSTED"              # added to the student's invoice and the books

    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="loans")
    borrower_student = models.ForeignKey("students.Student", null=True, blank=True, on_delete=models.PROTECT, related_name="library_loans")
    borrower_user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="library_loans")
    issued_on = models.DateField()
    due_on = models.DateField()
    returned_on = models.DateField(null=True, blank=True)
    fine_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    fine_status = models.CharField(max_length=12, choices=FineStatus.choices, default=FineStatus.NONE)
    issued_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")


class Reservation(TenantModel):
    class Status(models.TextChoices):
        WAITING = "WAITING"
        READY = "READY"          # a copy has come back and is held for this person
        FULFILLED = "FULFILLED"
        CANCELLED = "CANCELLED"

    book = models.ForeignKey(Book, on_delete=models.PROTECT, related_name="reservations")
    borrower_student = models.ForeignKey("students.Student", null=True, blank=True, on_delete=models.PROTECT, related_name="library_reservations")
    borrower_user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.PROTECT, related_name="library_reservations")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.WAITING)
    created_at = models.DateTimeField(auto_now_add=True)
    ready_on = models.DateField(null=True, blank=True)
