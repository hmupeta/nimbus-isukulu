from django.db import migrations

from tenancy.rls import enable_rls


class Migration(migrations.Migration):
    dependencies = [("chat", "0001_initial"), ("tenancy", "0002_rls_support")]
    operations = [enable_rls("chat_conversation"), enable_rls("chat_member"), enable_rls("chat_message")]
