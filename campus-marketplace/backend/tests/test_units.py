"""Focused checks for request validation and isolated marketplace helpers."""

import base64
import os
import unittest
from datetime import datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import patch

from fastapi import HTTPException
from PIL import Image
from pydantic import ValidationError
from verification_mail import app_link

# The API initializes its schema at import time. Use a private in-memory database.
with patch.dict(os.environ, {"DATABASE_URL": "sqlite://"}):
    from main import ListingIn, NewPassword, encode_photo, end_time, utc_string


class MarketplaceUnitTests(unittest.TestCase):
    def test_password_byte_limit(self):
        NewPassword(password="é" * 36)
        with self.assertRaises(ValidationError):
            NewPassword(password="é" * 37)

    def test_listing_validation(self):
        fields = dict(
            title="Campus Tutoring",
            description="Algebra tutoring on campus",
            category="Tutoring",
            location="Library",
        )
        ListingIn(**fields, price=0, duration_minutes=10)
        with self.assertRaises(ValidationError):
            ListingIn(**fields, price=-1, duration_minutes=30)
        with self.assertRaises(ValidationError):
            ListingIn(**fields, price=2500, duration_minutes=9)

    def test_photo_encoding(self):
        original = BytesIO()
        Image.new("RGB", (800, 400)).save(original, format="PNG")
        encoded = base64.b64encode(original.getvalue()).decode("ascii")
        content, revision = encode_photo(encoded, 512)
        with Image.open(BytesIO(content)) as photo:
            self.assertEqual(photo.format, "JPEG")
            self.assertEqual(photo.size, (512, 256))
        self.assertEqual(encode_photo(encoded, 512)[1], revision)
        with self.assertRaises(HTTPException) as failure:
            encode_photo("not an image", 512)
        self.assertEqual(failure.exception.status_code, 400)

    def test_appointment_time(self):
        start = datetime(2026, 12, 31, 23, 45)
        end = end_time(start, 30)
        self.assertEqual(end - start, timedelta(minutes=30))
        self.assertEqual(
            datetime.fromisoformat(utc_string(end)),
            datetime(2027, 1, 1, 0, 15, tzinfo=timezone.utc),
        )

    def test_email_link_origin(self):
        with patch.dict(os.environ, {"PUBLIC_APP_URL": "http://127.0.0.1:8000"}):
            self.assertEqual(
                app_link(verify_email="a+b"),
                "http://127.0.0.1:8000/#verify_email=a%2Bb",
            )
        with patch.dict(os.environ, {"PUBLIC_APP_URL": "http://example.com"}):
            with self.assertRaises(OSError):
                app_link(verify_email="test")
