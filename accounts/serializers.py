from django.contrib.auth.hashers import make_password
from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "role", "is_enabled", "password"]

    def validate_email(self, v):
        v = v.strip().lower()
        qs = User.objects.filter(email__iexact=v)
        if self.instance is not None:
            qs = qs.exclude(id=self.instance.id)
        if qs.exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return v

    def validate_password(self, v):
        if v and len(v) < 8:
            raise serializers.ValidationError("Use at least 8 characters.")
        return v

    def validate(self, attrs):
        if self.instance is None and not attrs.get("password"):
            raise serializers.ValidationError({"password": "A password is required for a new user."})
        return attrs

    def create(self, validated):
        pw = validated.pop("password")
        user = User(**validated, must_change_password=True)
        user.password = make_password(pw)
        user.save()
        return user

    def update(self, instance, validated):
        pw = validated.pop("password", None)
        for k, v in validated.items():
            setattr(instance, k, v)
        if pw:
            instance.password = make_password(pw)
        instance.save()
        return instance
