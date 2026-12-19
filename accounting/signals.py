from django.db.models.signals import post_save


def on_payment_saved(sender, instance, created, **kwargs):
    """Every payment, however it arrives (cash, bank, mobile money, card), posts to the ledger.
    A voided payment is reversed. Both are idempotent."""
    from .services import post_payment, reverse_payment
    if instance.is_void:
        reverse_payment(instance)
    elif created:
        post_payment(instance)


def connect():
    from fees.models import Payment
    post_save.connect(on_payment_saved, sender=Payment, dispatch_uid="accounting.payment_saved")
