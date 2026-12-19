from rest_framework import serializers

from .models import FeeItem


class FeeItemSerializer(serializers.ModelSerializer):
    term_name = serializers.CharField(source="term.name", read_only=True)
    grade_level_name = serializers.CharField(source="grade_level.name", read_only=True, default=None)

    class Meta:
        model = FeeItem
        fields = ["id", "name", "amount", "term", "term_name", "grade_level", "grade_level_name", "income_code", "kind"]

    def validate_income_code(self, v):
        from accounting.chart import income_codes
        if v not in income_codes():
            raise serializers.ValidationError("Choose an income account from the chart of accounts (for example 4010).")
        return v

    def validate_amount(self, v):
        if v <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return v
