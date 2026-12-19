import os

from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from students.models import Student

from . import online, service
from .models import SubscriptionAttempt, SubscriptionInvoice
from .platform import platform_cfg

METHODS = {"MTN_MOMO": "MTN Mobile Money", "AIRTEL_MONEY": "Airtel Money", "STRIPE": "Card (Stripe)", "PAYPAL": "PayPal"}


class BillingView(APIView):
    """A school's own bill and how to pay it. Only the school admin and the bursar see it."""
    permission_classes = [only("ADMIN", "FINANCE")]

    def get(self, request):
        sub = service.get_sub()
        pupils = Student.objects.filter(status="ACTIVE").count()
        band, price = service.band_for(pupils)
        today = service.timezone.localdate()
        return Response({
            "state": service.state(sub), "trialEnds": sub.trial_ends, "paidThrough": sub.paid_through,
            "pupilCount": pupils, "band": band, "pricePerTerm": float(price), "setupFee": float(service.SETUP_FEE),
            "invoices": [{"number": i.number, "label": i.label, "kind": i.kind, "amount": float(i.amount), "status": i.status,
                          "dueOn": i.due_on, "band": i.band, "pupilCount": i.pupil_count}
                         for i in SubscriptionInvoice.objects.order_by("-issued_on", "-number")],
            "payment": {
                "momoNumber": os.environ.get("PLATFORM_MOMO_NUMBER", ""), "momoName": os.environ.get("PLATFORM_MOMO_NAME", ""),
                "bankName": os.environ.get("PLATFORM_BANK_NAME", ""), "bankAccountName": os.environ.get("PLATFORM_BANK_ACCOUNT_NAME", ""),
                "bankAccountNo": os.environ.get("PLATFORM_BANK_ACCOUNT_NO", ""), "bankBranch": os.environ.get("PLATFORM_BANK_BRANCH", ""),
                "howToReference": "Always quote the invoice number (SUB-…) as the reference, then send your proof of payment to the platform.",
            },
            "payOnline": {"mode": platform_cfg().mode, "testMode": platform_cfg().mode == "TEST",
                          "methods": [{"id": m, "label": METHODS[m]} for m in online.enabled_methods()]},
            "gracePeriodDays": service.GRACE_DAYS, "termDays": service.TERM_DAYS, "today": today,
        })


def attempt_dict(a):
    return {"id": str(a.id), "reference": a.reference, "status": a.status, "method": a.method,
            "methodLabel": METHODS.get(a.method, a.method), "amount": float(a.amount), "currency": a.currency,
            "chargeCurrency": a.charge_currency, "chargeAmount": float(a.charge_amount) if a.charge_amount is not None else None,
            "providerRef": a.provider_ref, "failureReason": a.failure_reason, "note": a.note, "checkoutUrl": a.checkout_url,
            "msisdn": a.msisdn, "invoiceNumber": a.invoice.number, "testMode": a.gateway == "SIMULATOR",
            "paymentRecorded": a.payment_id is not None, "expiresAt": a.expires_at}


class PayInvoiceView(APIView):
    """The school's admin pays a platform invoice. Open even when the school is suspended: paying is how it gets back."""
    permission_classes = [only("ADMIN")]

    def post(self, request, number):
        inv = SubscriptionInvoice.objects.filter(number=number).first()
        if inv is None:
            raise NotFound("No such invoice.")
        d = request.data
        try:
            a = online.initiate(request.user, inv, str(d.get("method") or ""), str(d.get("phone") or ""), str(d.get("email") or ""))
        except online.PendingExists as e:
            return Response({"detail": "A payment for this invoice is already waiting. Approve it on your phone or wait for it to time out.",
                             "attempt": attempt_dict(e.attempt)}, status=409)
        return Response(attempt_dict(a), status=201)


class AttemptView(APIView):
    permission_classes = [only("ADMIN", "FINANCE")]

    def get(self, request, pk):
        a = SubscriptionAttempt.objects.select_related("invoice").filter(id=pk).first()
        if a is None:
            raise NotFound()
        return Response(attempt_dict(online.refresh(a.id)))


class CancelAttemptView(APIView):
    permission_classes = [only("ADMIN")]

    def post(self, request, pk):
        a = SubscriptionAttempt.objects.select_related("invoice").filter(id=pk).first()
        if a is None:
            raise NotFound()
        if a.status != "PENDING":
            return Response({"detail": "This payment has already finished."}, status=409)
        return Response(attempt_dict(online.cancel(a)))


class SimulateAttemptView(APIView):
    """Test mode only: finish a simulated payment by hand, to rehearse every outcome."""
    permission_classes = [only("ADMIN")]

    def post(self, request, pk):
        a = SubscriptionAttempt.objects.select_related("invoice").filter(id=pk).first()
        if a is None:
            raise NotFound()
        if platform_cfg().mode != "TEST" or a.gateway != "SIMULATOR":
            raise PermissionDenied("Simulated results are only available in Test mode.")
        outcome = request.data.get("outcome")
        if outcome not in ("success", "fail"):
            raise ValidationError({"outcome": "Use success or fail."})
        return Response(attempt_dict(online.settle(a.id, "SUCCEEDED" if outcome == "success" else "FAILED", "Declined (simulated)", f"SIM-{a.reference}")))
