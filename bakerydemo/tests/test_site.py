"""Characterization tests: pin what the site does today, before any upgrade.

Expected values are snapshots of what the running 2022 site (Wagtail 2.16 /
Django 4.0) actually returned, recorded once with:

    RECORD_SNAPSHOTS=1 python manage.py test bakerydemo.tests

After recording, neither these tests nor the snapshots change: the code is
fixed until they pass. They run on a copy of the working DB (see runner.py).

Imports are written to work on both the legacy and the upgraded Wagtail.
"""
import hashlib
import json
import os
import re
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from unittest import mock

from django.contrib.staticfiles import finders
from django.core import mail
from django.core.serializers.json import DjangoJSONEncoder
from django.test import TestCase

try:  # Wagtail >= 3
    from wagtail.models import Collection, Page, Site
except ImportError:  # Wagtail 2.x
    from wagtail.core.models import Collection, Page, Site
try:
    from wagtail.fields import StreamField
except ImportError:
    from wagtail.core.fields import StreamField
try:
    from wagtail.models import Revision
except ImportError:
    from wagtail.core.models import PageRevision as Revision
try:  # Wagtail >= 5
    from wagtail.contrib.search_promotions.models import Query
except ImportError:
    from wagtail.search.models import Query
from wagtail.contrib.forms.models import FormSubmission
from wagtail.images.models import Image
from taggit.models import Tag

from bakerydemo.base.models import (
    FooterText, FormField, FormPage, GalleryPage, HomePage, People, StandardPage,
)
from bakerydemo.blog.models import (
    BlogIndexPage, BlogPage, BlogPageTag, BlogPeopleRelationship,
)
from bakerydemo.breads.models import (
    BreadIngredient, BreadPage, BreadsIndexPage, BreadType, Country,
)
from bakerydemo.locations.models import (
    LocationOperatingHours, LocationPage, LocationsIndexPage,
)

SNAPSHOTS = Path(__file__).parent / "snapshots"
RECORD = os.environ.get("RECORD_SNAPSHOTS") == "1"

# LocationPage.is_open() reads the wall clock; pin it to Wednesday 10:00.
FIXED_NOW = datetime(2026, 12, 9, 10, 0)


class FixedDatetime(datetime):
    @classmethod
    def now(cls, tz=None):
        return FIXED_NOW


# Every user-facing page in the example data.
PAGE_URLS = [
    "/",
    "/breads/",
    "/breads/anadama-bread/", "/breads/anpan/", "/breads/appam-hoppers/",
    "/breads/arepa/", "/breads/bagel/",
    "/breads/baguette-french-stick-french-bread/", "/breads/bammy/",
    "/breads/bazin/", "/breads/bhakri/", "/breads/black-bread/",
    "/breads/bolani/",
    "/locations/",
    "/locations/new-york/", "/locations/reykjavik/", "/locations/london/",
    "/locations/wellington/", "/locations/hofn/", "/locations/akranes/",
    "/blog/",
    "/blog/wild-yeast/", "/blog/bread-circuses/", "/blog/icelandic-baking/",
    "/blog/joy-baking-soda/", "/blog/sliced-bread/",
    "/blog/desserts-benefits/",
    "/gallery/",
    "/contact-us/",
    "/about/",
]

# Other screens: pagination, tag archive, search, not-found, redirects.
EXTRA_URLS = [
    "/breads/?page=2", "/breads/?page=999", "/breads/?page=abc",
    "/blog/tags/", "/blog/tags/yeast/", "/blog/tags/bike/",
    "/blog/tags/no-such-tag/",
    "/search/", "/search/?q=", "/search/?q=bread", "/search/?q=Reykjavik",
    "/search/?q=yeast", "/search/?q=bread&page=2", "/search/?q=bread&page=x",
    "/search/?q=zzznomatchzzz",
    "/search?q=bread",  # header search form posts here (no trailing slash)
    "/no-such-page/",
    "/breads/no-such-bread/",
]

API_URLS = [
    "/api/v2/pages/",
    "/api/v2/pages/?offset=20",
    "/api/v2/pages/?limit=5&offset=3",
    "/api/v2/pages/?type=breads.BreadPage&fields=*",
    "/api/v2/pages/?type=blog.BlogPage&fields=*",
    "/api/v2/pages/?type=locations.LocationPage&fields=*",
    "/api/v2/pages/?type=base.HomePage&fields=*",
    "/api/v2/pages/?child_of=3",
    "/api/v2/pages/?descendant_of=61&order=title",
    "/api/v2/pages/?order=-title",
    "/api/v2/pages/?search=bread",
    "/api/v2/pages/?fields=title,slug,url_path",
    "/api/v2/pages/?no_such_param=1",
    "/api/v2/pages/find/?html_path=/breads/",
    "/api/v2/pages/find/?html_path=/no-such-page/",
    "/api/v2/pages/999999/",
    "/api/v2/images/",
    "/api/v2/images/?offset=20",
    "/api/v2/images/?fields=*",
    "/api/v2/images/?search=bread",
    "/api/v2/images/999999/",
    "/api/v2/documents/",
]

RENDITION_HASH = re.compile(r"\.[0-9a-f]{8}\.")
# Django storage appends _XXXXXXX when a rendition file name already exists
# (test transactions roll back rendition rows but not the files).
RENDITION_SUFFIX = re.compile(r"(/media/images/[^\"'\s)]*?)_[A-Za-z0-9]{7}(\.[A-Za-z]+)")
# Accessibility hints newer Django adds to form inputs; not visible on screen.
IGNORED_ATTRS = {"aria-describedby", "aria-invalid"}
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input",
             "link", "meta", "source", "track", "wbr"}


def _norm(value):
    value = RENDITION_HASH.sub(".<hash>.", " ".join(value.split()))
    return RENDITION_SUFFIX.sub(r"\1\2", value)


class _DomDump(HTMLParser):
    """Flatten HTML to comparable lines: tags with sorted attrs, and text."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines = []

    def handle_decl(self, decl):
        self.lines.append(f"<!{decl}>")

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("name") == "csrfmiddlewaretoken":
            attrs["value"] = "<csrf>"
        parts = [tag] + [
            k if v is None else f'{k}="{_norm(v)}"'
            for k, v in sorted(attrs.items()) if k not in IGNORED_ATTRS
        ]
        self.lines.append("<" + " ".join(parts) + ">")

    def handle_endtag(self, tag):
        if tag not in VOID_TAGS:
            self.lines.append(f"</{tag}>")

    def handle_data(self, data):
        text = " ".join(data.split())
        if text:
            self.lines.append(text)


def dom(html):
    parser = _DomDump()
    parser.feed(html)
    parser.close()
    return parser.lines


def to_json(value):
    return json.loads(json.dumps(value, cls=DjangoJSONEncoder))


class SnapshotTestCase(TestCase):
    maxDiff = None

    def snapshot(self, name, actual):
        """Compare a {key: value} dict to snapshots/<name>.json, key by key."""
        path = SNAPSHOTS / f"{name}.json"
        actual = to_json(actual)
        if RECORD:
            SNAPSHOTS.mkdir(exist_ok=True)
            path.write_text(
                json.dumps(actual, indent=1, ensure_ascii=False, sort_keys=True) + "\n",
                encoding="utf-8")
            return
        expected = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(sorted(actual), sorted(expected), f"{name}: keys differ")
        for key in expected:
            with self.subTest(snapshot=name, key=key):
                self.assertEqual(actual[key], expected[key])

    def screen(self, response):
        result = {"status": response.status_code}
        if response.status_code in (301, 302):
            result["location"] = response["Location"]
        if response.get("Content-Type", "").startswith("text/html"):
            result["dom"] = dom(response.content.decode("utf-8"))
        return result


@mock.patch("bakerydemo.locations.models.datetime", FixedDatetime)
class ScreenTests(SnapshotTestCase):
    """What a visitor sees: every page renders the same HTML structure and text."""

    def test_pages(self):
        self.snapshot("pages", {
            url: self.screen(self.client.get(url)) for url in PAGE_URLS})

    def test_other_screens(self):
        self.snapshot("screens", {
            url: self.screen(self.client.get(url)) for url in EXTRA_URLS})

    def test_redirects_followed(self):
        # Unknown tag: redirect to the blog with a message; slashless search.
        result = {}
        for url in ["/blog/tags/no-such-tag/", "/search?q=bread"]:
            response = self.client.get(url, follow=True)
            result[url] = dict(self.screen(response), chain=response.redirect_chain)
        self.snapshot("redirects", result)

    def test_sitemap(self):
        response = self.client.get("/sitemap.xml")
        self.snapshot("sitemap", {
            "status": response.status_code,
            "content_type": response["Content-Type"],
            "body": " ".join(response.content.decode("utf-8").split()),
        })

    def test_location_closed_out_of_hours(self):
        sunday_night = datetime(2026, 12, 13, 23, 0)
        with mock.patch.object(FixedDatetime, "now", classmethod(lambda cls, tz=None: sunday_night)):
            html = self.client.get("/locations/reykjavik/").content.decode("utf-8")
        self.assertIn("Sorry, this location is currently closed", html)

    def test_static_assets(self):
        """CSS/JS/fonts/images the pages load are found and byte-identical."""
        refs = set()
        for url in PAGE_URLS:
            for line in dom(self.client.get(url).content.decode("utf-8")):
                refs.update(re.findall(r'(?:href|src)="/static/([^"?#]+)"', line))
        files = {}
        todo = sorted(refs)
        while todo:
            rel = todo.pop()
            if rel in files:
                continue
            found = finders.find(rel)
            files[rel] = hashlib.sha256(Path(found).read_bytes()).hexdigest() if found else None
            if found and rel.endswith(".css"):
                css = Path(found).read_text(encoding="utf-8", errors="replace")
                for ref in re.findall(r"url\(['\"]?([^'\")?#]+)", css):
                    if not ref.startswith(("data:", "http:", "https:", "/")):
                        todo.append(os.path.normpath(os.path.join(os.path.dirname(rel), ref)).replace("\\", "/"))
        self.snapshot("static", files)


@mock.patch("bakerydemo.locations.models.datetime", FixedDatetime)
class SearchTests(SnapshotTestCase):
    def test_search_records_query_hits(self):
        before = Query.get("bread").hits
        self.client.get("/search/?q=bread")
        self.assertEqual(Query.get("bread").hits, before + 1)


@mock.patch("bakerydemo.locations.models.datetime", FixedDatetime)
class ContactFormTests(SnapshotTestCase):
    """A visitor sends the contact form: stored, emailed, thanked."""

    VALID = {
        "subject": "Hello",
        "your_name": "Ada",
        "your_email": "ada@example.com",
        "purpose": "Question",
        "body": "Do you bake rye on Sundays?",
    }

    def submissions(self):
        result = []
        for s in FormSubmission.objects.order_by("id"):
            data = s.form_data
            result.append(json.loads(data) if isinstance(data, str) else data)
        return result

    def test_valid_submission(self):
        before = self.submissions()
        response = self.client.post("/contact-us/", self.VALID)
        after = self.submissions()
        self.assertEqual(after[:len(before)], before)
        self.snapshot("contact_valid", {
            "screen": self.screen(response),
            "new_submissions": after[len(before):],
            "mail": [
                {"subject": m.subject, "to": m.to, "from": m.from_email, "body": m.body}
                for m in mail.outbox
            ],
        })

    def test_invalid_submissions(self):
        count = FormSubmission.objects.count()
        result = {}
        for name, data in {
            "empty": {},
            "bad_email": dict(self.VALID, your_email="not-an-email"),
            "bad_choice": dict(self.VALID, purpose="Nope"),
        }.items():
            result[name] = self.screen(self.client.post("/contact-us/", data))
        self.assertEqual(FormSubmission.objects.count(), count)
        self.assertEqual(mail.outbox, [])
        self.snapshot("contact_invalid", result)


class ApiTests(SnapshotTestCase):
    """External integrations read pages and images as JSON: same responses."""

    def fetch(self, url):
        response = self.client.get(url)
        result = {"status": response.status_code}
        if response.status_code in (301, 302):
            result["location"] = response["Location"]
        else:
            result["json"] = response.json()
        return result

    def test_listings(self):
        self.snapshot("api", {url: self.fetch(url) for url in API_URLS})

    def test_page_details(self):
        self.snapshot("api_pages", {
            str(pk): self.fetch(f"/api/v2/pages/{pk}/")
            for pk in Page.objects.order_by("id").values_list("id", flat=True)})

    def test_image_details(self):
        self.snapshot("api_images", {
            str(pk): self.fetch(f"/api/v2/images/{pk}/")
            for pk in Image.objects.order_by("id").values_list("id", flat=True)})


def _field_values(obj, local_only=True):
    cls = type(obj)
    values = {}
    for f in cls._meta.concrete_fields:
        if local_only and f.model is not cls:
            continue
        if isinstance(f, StreamField):
            v = f.get_prep_value(getattr(obj, f.attname))
            values[f.name] = json.loads(v) if isinstance(v, str) else v
        else:
            values[f.attname] = f.value_from_object(obj)
    for f in cls._meta.many_to_many:
        if f.model is cls:
            values[f.name] = sorted(x.pk for x in getattr(obj, f.name).all())
    return values


PAGE_CORE_FIELDS = [
    "title", "slug", "path", "depth", "url_path", "live", "seo_title",
    "search_description", "show_in_menus", "first_published_at",
    "last_published_at",
]


def data_fingerprint():
    data = {}
    counts = {
        "pages": Page.objects.count(),
        "live_pages": Page.objects.live().count(),
        "images": Image.objects.count(),
        "revisions": Revision.objects.count(),
        "form_submissions": FormSubmission.objects.count(),
        "tags": Tag.objects.count(),
    }
    for model in [HomePage, StandardPage, GalleryPage, FormPage, BlogIndexPage,
                  BlogPage, BreadsIndexPage, BreadPage, LocationsIndexPage,
                  LocationPage, People, FooterText, BreadIngredient, BreadType,
                  Country, BlogPageTag, BlogPeopleRelationship,
                  LocationOperatingHours, FormField, Collection, Site]:
        counts[model._meta.label] = model.objects.count()
    data["counts"] = counts

    for page in Page.objects.order_by("path"):
        specific = page.specific
        entry = {f: getattr(page, f) for f in PAGE_CORE_FIELDS}
        entry["type"] = type(specific)._meta.label
        if type(specific) is not Page:
            entry["fields"] = _field_values(specific)
        if isinstance(specific, BlogPage):
            entry["authors"] = [r.people_id for r in specific.blog_person_relationship.all()]
            entry["tags"] = sorted(t.slug for t in specific.tags.all())
        if isinstance(specific, LocationPage):
            entry["hours"] = [
                [h.sort_order, h.day, h.opening_time, h.closing_time, h.closed]
                for h in specific.hours_of_operation.all()]
        if isinstance(specific, FormPage):
            entry["form_fields"] = [
                [f.sort_order, f.clean_name, f.label, f.field_type, f.required,
                 f.choices, f.default_value, f.help_text]
                for f in specific.form_fields.all()]
        data[f"page {page.pk}"] = entry

    for model in [People, FooterText, BreadIngredient, BreadType, Country]:
        for obj in model.objects.order_by("pk"):
            data[f"{model._meta.label} {obj.pk}"] = _field_values(obj)
    for image in Image.objects.order_by("pk"):
        data[f"image {image.pk}"] = {
            "title": image.title, "file": image.file.name,
            "width": image.width, "height": image.height,
            "focal_point": [image.focal_point_x, image.focal_point_y,
                            image.focal_point_width, image.focal_point_height],
            "collection": image.collection_id,
            "tags": sorted(t.slug for t in image.tags.all()),
        }
    for c in Collection.objects.order_by("path"):
        data[f"collection {c.pk}"] = [c.name, c.path, c.depth]
    for s in Site.objects.order_by("pk"):
        data[f"site {s.pk}"] = [s.hostname, s.port, s.site_name, s.root_page_id, s.is_default_site]
    for t in Tag.objects.order_by("pk"):
        data[f"tag {t.pk}"] = [t.name, t.slug]
    return data


class DataTests(SnapshotTestCase):
    """The DB content survives the upgrade: counts and every stored value.

    New columns added by an upgrade did not hold data before, so a recorded
    record only has to be a subset of today's.
    """

    def test_data(self):
        actual = to_json(data_fingerprint())
        if RECORD:
            self.snapshot("data", actual)
            return
        expected = json.loads((SNAPSHOTS / "data.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(actual), sorted(expected), "records differ")
        self.assertEqual(actual["counts"], expected["counts"])
        for key, record in expected.items():
            with self.subTest(record=key):
                self.assertEqual(_subset(record, actual[key]), record)


def _subset(expected, actual):
    """actual trimmed to the dict keys expected has (recursively)."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        return {k: _subset(v, actual[k]) if k in actual else "<missing>"
                for k, v in expected.items()}
    return actual
