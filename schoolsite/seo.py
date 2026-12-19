"""Search-engine pages for each school's website. The page is built on the server, so Google reads the real
title, description, picture and school details without running any script."""
import html
import json
from pathlib import Path

from django.conf import settings
from django.http import HttpResponse
from django.utils import timezone

from tenancy.context import tenant_context
from tenancy.models import Tenant

from .models import HeroSlide, SiteSettings

_NO_INDEX = '<meta name="robots" content="noindex, nofollow" />'


def _index_html():
    path = Path(settings.FRONTEND_DIST) / "index.html"
    return path.read_text(encoding="utf-8") if path.exists() else None


def _school_data(tenant):
    """Everything the page needs about one school, read inside that school's own context."""
    with tenant_context(tenant.id):
        s = SiteSettings.objects.get_or_create()[0]
        hero = HeroSlide.objects.filter(active=True).first()
        return s, hero


def _meta_block(tenant, s, hero, base):
    name = tenant.name
    url = f"{base}/site/{tenant.slug}"
    desc_src = s.tagline or (s.about or "")
    desc = " ".join(desc_src.split())[:155] or f"Official website of {name}: news, events, gallery and admissions."
    image = f"{base}/api/public/sites/{tenant.slug}/media/hero/{hero.id}" if hero and hero.image else ""
    ld = {"@context": "https://schema.org", "@type": "School", "name": name, "url": url, "description": desc}
    if s.phone:
        ld["telephone"] = s.phone
    if s.email:
        ld["email"] = s.email
    if s.address:
        ld["address"] = {"@type": "PostalAddress", "streetAddress": s.address}
    if s.facebook_url:
        ld["sameAs"] = [s.facebook_url]
    if image:
        ld["image"] = image
    tags = [
        f"<title>{html.escape(name)} | Official website</title>",
        f'<meta name="description" content="{html.escape(desc, quote=True)}" />',
        f'<link rel="canonical" href="{html.escape(url, quote=True)}" />',
        '<meta property="og:type" content="website" />',
        f'<meta property="og:title" content="{html.escape(name, quote=True)}" />',
        f'<meta property="og:description" content="{html.escape(desc, quote=True)}" />',
        f'<meta property="og:url" content="{html.escape(url, quote=True)}" />',
        '<meta name="twitter:card" content="summary_large_image" />',
    ]
    if image:
        tags.append(f'<meta property="og:image" content="{html.escape(image, quote=True)}" />')
    if not s.published:
        tags.append(_NO_INDEX)
    # Inline JSON-LD: escape "<" so no text can close the script tag early.
    tags.append('<script type="application/ld+json">' + json.dumps(ld, ensure_ascii=True).replace("<", "\\u003c") + "</script>")
    return "\n    ".join(tags)


def school_page(request, slug):
    """Serves the school's website with its own search details in the page head."""
    index = _index_html()
    if index is None:
        return HttpResponse("Frontend is not built (frontend/dist is missing).", status=404)
    tenant = Tenant.objects.filter(slug=slug, status="ACTIVE").first()
    if tenant is None:
        return HttpResponse(_with_head(index, _NO_INDEX + "<title>Page not found</title>"), status=404, content_type="text/html; charset=utf-8")
    s, hero = _school_data(tenant)
    base = request.build_absolute_uri("/").rstrip("/")
    return HttpResponse(_with_head(index, _meta_block(tenant, s, hero, base)), content_type="text/html; charset=utf-8")


def _with_head(index, block):
    """Replaces the platform's own title with the school's tags, keeping the rest of the app page."""
    import re
    out = re.sub(r"<title>.*?</title>", "", index, count=1, flags=re.S)
    return out.replace("</head>", "    " + block + "\n  </head>", 1)


def robots(request):
    base = request.build_absolute_uri("/").rstrip("/")
    body = "User-agent: *\nAllow: /site/\nAllow: /welcome\nDisallow: /api/\nDisallow: /login\nSitemap: " + base + "/sitemap.xml\n"
    return HttpResponse(body, content_type="text/plain; charset=utf-8")


def sitemap(request):
    base = request.build_absolute_uri("/").rstrip("/")
    urls = [f"{base}/welcome"]
    for t in Tenant.objects.filter(status="ACTIVE").order_by("slug"):
        s, _ = _school_data(t)
        if s and s.published:
            urls.append(f"{base}/site/{t.slug}")
    today = timezone.localdate().isoformat()
    items = "".join(f"<url><loc>{html.escape(u)}</loc><lastmod>{today}</lastmod></url>" for u in urls)
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + items + "</urlset>"
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")
