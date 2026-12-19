import datetime
import mimetypes

from django.http import FileResponse, Http404
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import only
from tenancy.context import tenant_context
from tenancy.models import Tenant
from tenancy.viewsets import parse_uuid

from .models import GalleryImage, HeroSlide, NewsPost, SchoolEvent, SiteSettings

ADMIN = ("ADMIN", "HEADMASTER")
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_IMAGE = 5 * 1024 * 1024
KINDS = {"hero": HeroSlide, "news": NewsPost, "gallery": GalleryImage, "events": SchoolEvent}


def _settings():
    return SiteSettings.objects.get_or_create()[0]


def _public_tenant(slug):
    t = Tenant.objects.filter(slug=slug, status="ACTIVE").first()
    if t is None:
        raise Http404()
    return t


def _media_url(slug, kind, obj):
    return f"/api/public/sites/{slug}/media/{kind}/{obj.id}" if obj.image else None


def _check_image(f):
    if f is None:
        raise ValidationError({"image": "Choose an image."})
    name = (f.name or "").lower()
    if not any(name.endswith(e) for e in IMAGE_EXT):
        raise ValidationError({"image": "Use a JPG, PNG or WebP picture."})
    if f.size > MAX_IMAGE:
        raise ValidationError({"image": "Pictures must be 5 MB or smaller."})


def settings_out(s):
    return {"published": s.published, "tagline": s.tagline, "about": s.about, "phone": s.phone, "email": s.email,
            "address": s.address, "mapUrl": s.map_url, "facebookUrl": s.facebook_url, "whatsapp": s.whatsapp,
            "accent": s.accent, "admissionsOpen": s.admissions_open, "admissionsNote": s.admissions_note}


def item_out(kind, o, slug=None, public=False):
    base = {"id": str(o.id)}
    if kind == "hero":
        base.update({"title": o.title, "subtitle": o.subtitle, "buttonLabel": o.button_label, "buttonUrl": o.button_url, "order": o.order, "active": o.active})
    elif kind == "news":
        base.update({"title": o.title, "body": o.body, "published": o.published, "publishedAt": o.published_at})
    elif kind == "gallery":
        base.update({"caption": o.caption, "album": o.album, "order": o.order, "published": o.published})
    elif kind == "events":
        base.update({"title": o.title, "startsOn": o.starts_on, "endsOn": o.ends_on, "location": o.location,
                     "description": o.description, "published": o.published})
    if hasattr(o, "image") and o.image:
        base["imageUrl"] = _media_url(slug, kind, o) if slug else None
    return base


# ---------- public: what families see ----------
class PublicSiteView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug):
        t = _public_tenant(slug)
        with tenant_context(t.id):
            s = _settings()
            if not s.published:
                raise Http404()
            today = timezone.localdate()
            hero = [item_out("hero", h, slug) for h in HeroSlide.objects.filter(active=True)]
            news = [item_out("news", n, slug) for n in NewsPost.objects.filter(published=True)[:6]]
            events = [item_out("events", e) for e in SchoolEvent.objects.filter(published=True, starts_on__gte=today - datetime.timedelta(days=7))[:6]]
            albums = {}
            for g in GalleryImage.objects.filter(published=True):
                albums.setdefault(g.album, []).append(item_out("gallery", g, slug))
            from schoolsetup.models import school_logo_url
            return Response({"school": t.name, "logo": school_logo_url(t), "site": settings_out(s), "hero": hero, "news": news, "events": events,
                             "gallery": [{"album": k, "images": v} for k, v in albums.items()]})


class PublicNewsView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug, pk):
        t = _public_tenant(slug)
        with tenant_context(t.id):
            if not _settings().published:
                raise Http404()
            n = NewsPost.objects.filter(id=pk, published=True).first()
            if n is None:
                raise Http404()
            return Response(item_out("news", n, slug))


class PublicMediaView(APIView):
    """Serves a picture only if it is published on the school's website. Nothing else on disk is reachable."""
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, slug, kind, pk):
        if kind not in KINDS:
            raise Http404()
        t = _public_tenant(slug)
        with tenant_context(t.id):
            if not _settings().published:
                raise Http404()
            o = KINDS[kind].objects.filter(id=pk).first()
            visible = (kind == "hero" and o and o.active) or (kind in ("news", "gallery") and o and o.published)
            if not o or not visible or not o.image:
                raise Http404()
            ctype = mimetypes.guess_type(o.image.name)[0] or "application/octet-stream"
            resp = FileResponse(o.image.open("rb"), content_type=ctype)
            resp["Cache-Control"] = "public, max-age=3600"
            return resp


# ---------- school admin: manage the website ----------
class SiteSettingsView(APIView):
    permission_classes = [only(*ADMIN)]

    def get(self, request):
        out = settings_out(_settings())
        out["slug"] = Tenant.objects.get(id=request.user.tenant_id).slug
        return Response(out)

    def put(self, request):
        s, d = _settings(), request.data
        fields = {"published": "published", "tagline": "tagline", "about": "about", "phone": "phone", "email": "email",
                  "address": "address", "map_url": "map_url", "facebook_url": "facebook_url", "whatsapp": "whatsapp",
                  "accent": "accent", "admissions_open": "admissions_open", "admissions_note": "admissions_note"}
        # the most each text box can hold; anything longer is refused with a message, never cut silently
        limits = {"tagline": 200, "phone": 40, "email": 254, "address": 250, "map_url": 600,
                  "facebook_url": 600, "whatsapp": 40, "accent": 9, "admissions_note": 300}
        for key, attr in fields.items():
            if key in d:
                val = d[key]
                if attr in ("published", "admissions_open"):
                    val = bool(val)
                if isinstance(val, str) and len(val) > limits.get(attr, 100000):
                    raise ValidationError({key: f"Use at most {limits[attr]} characters."})
                if attr == "accent" and val and not str(val).startswith("#"):
                    raise ValidationError({"accent": "Use a colour code such as #2F5597."})
                setattr(s, attr, val)
        s.save()
        return Response(settings_out(s))


class ContentView(APIView):
    """List and add hero slides, news, gallery pictures, or events. Pictures are checked for type and size."""
    permission_classes = [only(*ADMIN)]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request, kind):
        if kind not in KINDS:
            raise NotFound()
        slug = Tenant.objects.get(id=request.user.tenant_id).slug
        return Response([item_out(kind, o, slug) for o in KINDS[kind].objects.all()])

    def post(self, request, kind):
        if kind not in KINDS:
            raise NotFound()
        d, f = request.data, request.FILES.get("image")
        if kind == "events":
            obj = SchoolEvent.objects.create(title=str(d.get("title") or "")[:200], starts_on=datetime.date.fromisoformat(str(d["starts_on"])),
                                             ends_on=d.get("ends_on") or None, location=str(d.get("location") or "")[:200],
                                             description=str(d.get("description") or ""), published=bool(d.get("published", True)))
            return Response(item_out(kind, obj), status=201)
        if kind == "hero":
            _check_image(f)
            obj = HeroSlide.objects.create(image=f, title=str(d.get("title") or "")[:150], subtitle=str(d.get("subtitle") or "")[:250],
                                           button_label=str(d.get("button_label") or "")[:40], button_url=str(d.get("button_url") or "")[:200],
                                           order=int(d.get("order") or 0), active=True)
        elif kind == "news":
            if f is not None:
                _check_image(f)
            pub = bool(d.get("published", False))
            obj = NewsPost.objects.create(title=str(d.get("title") or "")[:200], body=str(d.get("body") or ""), image=f,
                                          published=pub, published_at=timezone.now() if pub else None)
        else:
            _check_image(f)
            obj = GalleryImage.objects.create(image=f, caption=str(d.get("caption") or "")[:200], album=str(d.get("album") or "General")[:80],
                                              order=int(d.get("order") or 0), published=True)
        slug = Tenant.objects.get(id=request.user.tenant_id).slug
        return Response(item_out(kind, obj, slug), status=201)


class ContentDetailView(APIView):
    """Edit the text, the order, or whether it is shown; or remove it."""
    permission_classes = [only(*ADMIN)]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def patch(self, request, kind, pk):
        if kind not in KINDS:
            raise NotFound()
        o = KINDS[kind].objects.filter(id=pk).first()
        if o is None:
            raise NotFound()
        d = request.data
        if kind == "news":
            if "published" in d:
                o.published = bool(d["published"])
                o.published_at = (o.published_at or timezone.now()) if o.published else None
            for k in ("title", "body"):
                if k in d:
                    setattr(o, k, str(d[k]))
        elif kind == "hero":
            for k, attr in {"title": "title", "subtitle": "subtitle", "button_label": "button_label", "button_url": "button_url"}.items():
                if k in d:
                    setattr(o, attr, str(d[k])[:250])
            if "active" in d:
                o.active = bool(d["active"])
            if "order" in d:
                o.order = int(d["order"])
        elif kind == "gallery":
            if "published" in d:
                o.published = bool(d["published"])
            for k in ("caption", "album"):
                if k in d:
                    setattr(o, k, str(d[k])[:200])
        else:
            if "published" in d:
                o.published = bool(d["published"])
            for k in ("title", "location", "description"):
                if k in d:
                    setattr(o, k, str(d[k]))
        o.save()
        slug = Tenant.objects.get(id=request.user.tenant_id).slug
        return Response(item_out(kind, o, slug))

    def delete(self, request, kind, pk):
        if kind not in KINDS:
            raise NotFound()
        o = KINDS[kind].objects.filter(id=pk).first()
        if o is None:
            raise NotFound()
        if o.image:
            o.image.delete(save=False)
        o.delete()
        return Response(status=204)
