# Reference only (not part of the Django app)

Java services from the earlier Spring Boot attempt: payment gateways (Stripe, PayPal, MTN, Airtel,
Zamtel, bank transfer), ledger posting, WhatsApp notifier, the 3-stage results approval workflow
and payroll runs. They are kept as the DESIGN to port, module by module, into Django apps.
Matching table designs are in ../reference-sql (note: V3/V4 there lack RLS; use tenancy/rls.py).
