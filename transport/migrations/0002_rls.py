from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("transport", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls(t) for t in ["transport_transportsettings", "transport_vehicle", "transport_route", "transport_stop",
                                          "transport_enrolment", "transport_trip", "transport_tripevent"]]
