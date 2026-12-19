import uuid

from django.db import models

from tenancy.models import TenantModel


def site_path(instance, filename):
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return f"site/{instance.tenant_id}/{uuid.uuid4().hex}{ext}"


class SiteSettings(TenantModel):
    published = models.BooleanField(default=False)          # the public website is only visible once the admin publishes it
    tagline = models.CharField(max_length=200, blank=True)
    about = models.TextField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    address = models.CharField(max_length=250, blank=True)
    map_url = models.URLField(max_length=600, blank=True)
    facebook_url = models.URLField(max_length=600, blank=True)
    whatsapp = models.CharField(max_length=40, blank=True)
    accent = models.CharField(max_length=9, default="#2F5597")
    admissions_open = models.BooleanField(default=True)
    admissions_note = models.CharField(max_length=300, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant"], name="uniq_site_settings")]


class HeroSlide(TenantModel):
    image = models.FileField(upload_to=site_path)
    title = models.CharField(max_length=150)
    subtitle = models.CharField(max_length=250, blank=True)
    button_label = models.CharField(max_length=40, blank=True)
    button_url = models.CharField(max_length=200, blank=True)
    order = models.IntegerField(default=0)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]


class NewsPost(TenantModel):
    title = models.CharField(max_length=200)
    body = models.TextField()
    image = models.FileField(upload_to=site_path, null=True, blank=True)
    published = models.BooleanField(default=False)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-published_at", "-created_at"]


class GalleryImage(TenantModel):
    image = models.FileField(upload_to=site_path)
    caption = models.CharField(max_length=200, blank=True)
    album = models.CharField(max_length=80, default="General")
    order = models.IntegerField(default=0)
    published = models.BooleanField(default=True)

    class Meta:
        ordering = ["album", "order", "id"]


class SchoolEvent(TenantModel):
    title = models.CharField(max_length=200)
    starts_on = models.DateField()
    ends_on = models.DateField(null=True, blank=True)
    location = models.CharField(max_length=200, blank=True)
    description = models.TextField(blank=True)
    published = models.BooleanField(default=True)

    class Meta:
        ordering = ["starts_on"]
