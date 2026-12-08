"""Test runner that uses a throwaway copy of the working DB and media.

The characterization tests check the site against its real data, so they need
that data; copying keeps the working DB and media/ untouched by test writes
(form submissions, image renditions), so every run starts from the same state.
"""
import os
import shutil
import tempfile

from django.conf import settings
from django.db import connection
from django.test.runner import DiscoverRunner
from django.test.utils import override_settings


class CopiedDBRunner(DiscoverRunner):
    def setup_databases(self, **kwargs):
        self._tmpdir = tempfile.mkdtemp(prefix="bakerydemo-test-")
        db = os.path.join(self._tmpdir, "bakerydemodb")
        shutil.copyfile(connection.settings_dict["NAME"], db)
        connection.close()
        connection.settings_dict["NAME"] = db

        media = os.path.join(self._tmpdir, "media")
        shutil.copytree(settings.MEDIA_ROOT, media)
        # A Maps key from .env must not leak into the rendered pages under test.
        self._media = override_settings(MEDIA_ROOT=media, GOOGLE_MAP_API_KEY="")
        self._media.enable()
        return None

    def teardown_databases(self, old_config, **kwargs):
        self._media.disable()
        connection.close()
        shutil.rmtree(self._tmpdir, ignore_errors=True)
