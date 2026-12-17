"""Run the built demo against a temporary database and check its HTTP contract."""

import base64
import http.cookiejar
import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

from PIL import Image

BACKEND = Path(__file__).resolve().parents[1]


class Browser:
    def __init__(self, origin):
        self.origin = origin
        self.client = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
        )

    def call(self, path, status=200, *, method="GET", body=None, site="same-origin"):
        payload = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(
            self.origin + path,
            data=payload,
            method=method,
            headers={"Content-Type": "application/json", "Sec-Fetch-Site": site},
        )
        try:
            result = self.client.open(request, timeout=5)
        except urllib.error.HTTPError as error:
            result = error
        with result:
            data = result.read()
            assert result.status == status, (path, status, result.status, data)
            if data and result.headers.get_content_type() == "application/json":
                data = json.loads(data)
            return data, result.headers


def check_app(origin, database, outbox):
    visitor, vendor, customer = (Browser(origin) for _ in range(3))
    index, _ = visitor.call("/")
    asset = re.search(rb'<script[^>]+src="(/assets/[^"]+)"', index)
    assert asset, "The demo did not serve the built frontend"
    visitor.call(asset.group(1).decode())
    visitor.call("/api/health")
    visitor.call("/api/me", 401)
    visitor.call("/api/missing", 404)

    credentials = {"email": "demo-vendor@lion.lmu.edu", "password": "Demo-password-123"}
    vendor_data = dict(credentials, role="vendor", name="Demo Vendor", campus="LMU")
    vendor.call(
        "/api/auth/register",
        400,
        method="POST",
        body=dict(vendor_data, email="vendor@example.com"),
    )
    vendor.call(
        "/api/auth/register", 400, method="POST", body=dict(vendor_data, campus="USC")
    )
    errors, _ = vendor.call(
        "/api/auth/register",
        422,
        method="POST",
        body=dict(vendor_data, password="Short!"),
    )
    assert errors["detail"][0]["loc"] == ["body", "password"]
    assert "Short!" not in json.dumps(errors)
    vendor.call(
        "/api/auth/register", 403, method="POST", body=vendor_data, site="cross-site"
    )
    session, headers = vendor.call(
        "/api/auth/register", 201, method="POST", body=dict(vendor_data, remember=True)
    )
    assert session["user"]["role"] == "vendor" and "token" not in session
    assert session["verification_sent"] and not session["user"]["email_verified"]
    first_token = json.loads(outbox.read_text().splitlines()[-1])[1]
    vendor.call("/api/me/verification-email", 429, method="POST")
    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE users SET verification_sent_at = datetime('now', '-31 minutes')"
        )
    vendor.call(
        "/api/auth/verify-email", 400, method="POST", body={"token": first_token}
    )
    vendor.call("/api/me/verification-email", 204, method="POST")
    vendor_token = json.loads(outbox.read_text().splitlines()[-1])[1]
    assert vendor_token != first_token
    assert all(
        value in headers["Set-Cookie"].lower()
        for value in ("httponly", "samesite=lax", "max-age=604800")
    )
    vendor.call("/api/auth/register", 409, method="POST", body=vendor_data)
    vendor.call("/api/auth/logout", 204, method="POST")
    vendor.call("/api/me", 401)
    vendor.call(
        "/api/auth/login",
        401,
        method="POST",
        body=dict(credentials, password="incorrect"),
    )
    _, headers = vendor.call("/api/auth/login", method="POST", body=credentials)
    assert "max-age" not in headers["Set-Cookie"].lower()
    assert vendor.call("/api/me")[0]["id"] == session["user"]["id"]
    customer.call(
        "/api/auth/register",
        201,
        method="POST",
        body=dict(
            credentials, email="demo-customer@lion.lmu.edu", name="Demo Customer"
        ),
    )

    people, _ = visitor.call("/api/users?search=DEMO&campus=LMU")
    assert {person["role"] for person in people} == {"customer", "vendor"}
    assert all(
        "email" not in person and "email_verified" not in person for person in people
    )
    assert not visitor.call("/api/users?search=demo&campus=USC")[0]
    assert not visitor.call("/api/users?search=%25")[0]
    customer_id = next(
        person["id"] for person in people if person["role"] == "customer"
    )
    assert visitor.call(f"/api/users/{customer_id}")[0]["name"] == "Demo Customer"
    visitor.call(
        "/api/me/business", 401, method="POST", body={"business_name": "Demo Studio"}
    )
    follow_path = f"/api/users/{customer_id}/follow"
    visitor.call(follow_path, 401, method="PUT")
    customer.call(follow_path, 400, method="PUT")
    for _ in range(2):
        summary, _ = vendor.call(follow_path, method="PUT")
        assert summary == {"followers": 1, "following": 0, "followed_by_you": True}
    assert visitor.call(follow_path)[0] == {
        "followers": 1,
        "following": 0,
        "followed_by_you": False,
    }
    vendor_follow_path = f"/api/users/{session['user']['id']}/follow"
    assert vendor.call(vendor_follow_path)[0]["following"] == 1
    for _ in range(2):
        assert vendor.call(follow_path, method="DELETE")[0]["followers"] == 0
    customer.call(vendor_follow_path, method="PUT")

    customer_token = json.loads(outbox.read_text().splitlines()[-1])[1]
    customer.call(
        "/api/auth/verify-email", 400, method="POST", body={"token": vendor_token}
    )

    data = dict(
        title="Campus Algebra",
        description="One-on-one algebra tutoring.",
        category="Tutoring",
        price=2500,
        location="Campus library",
    )
    vendor.call("/api/listings", 403, method="POST", body=data)
    verified, _ = vendor.call(
        "/api/auth/verify-email", method="POST", body={"token": vendor_token}
    )
    assert verified["email_verified"]
    vendor.call(
        "/api/auth/verify-email", 400, method="POST", body={"token": vendor_token}
    )

    image = BytesIO()
    Image.new("RGB", (600, 600), color="maroon").save(image, format="PNG")
    upload = base64.b64encode(image.getvalue()).decode()
    vendor.call(
        "/api/me/profile-image", 400, method="PUT", body={"image": "not-base64"}
    )
    vendor.call("/api/me/profile-image", method="PUT", body={"image": upload})
    public, _ = visitor.call(f"/api/vendors/{verified['id']}")
    assert "email" not in public["vendor"]
    avatar_url = public["vendor"]["avatar_url"]
    photo, photo_headers = visitor.call(avatar_url)
    assert photo_headers.get_content_type() == "image/jpeg"
    with Image.open(BytesIO(photo)) as thumbnail:
        assert thumbnail.size == (512, 512)
    vendor.call("/api/me/profile-image", method="DELETE")
    visitor.call(avatar_url, 404)

    vendor.call("/api/listings", 400, method="POST", body=data)
    vendor.call(
        "/api/listings", 400, method="POST", body=dict(data, photo="invalid-image")
    )
    draft, _ = vendor.call(
        "/api/listings", 201, method="POST", body=dict(data, active=False)
    )
    assert not draft["has_uploaded_photo"]
    draft_path = f"/api/listings/{draft['id']}"
    vendor.call(draft_path + "/visibility", 400, method="PATCH", body={"active": True})
    vendor.call(draft_path, 400, method="PUT", body=data | {"active": True})
    listing, _ = vendor.call(
        draft_path, method="PUT", body=dict(data, active=True, photo=upload)
    )
    assert listing["has_uploaded_photo"]
    service_photo, service_headers = visitor.call(listing["image"])
    assert service_headers.get_content_type() == "image/jpeg"
    with Image.open(BytesIO(service_photo)) as uploaded:
        assert uploaded.size == (600, 600)
    path = f"/api/listings/{listing['id']}"
    search = "/api/listings?search=algebra&category=Tutoring&campus=LMU"
    assert [row["id"] for row in visitor.call(search)[0]] == [listing["id"]]
    by_owner, listing_headers = visitor.call("/api/listings?search=demo+vendor")
    assert [row["id"] for row in by_owner] == [listing["id"]]
    assert listing_headers["Cache-Control"] == "no-store"
    assert not visitor.call(search.replace("LMU", "USC"))[0]
    vendor.call(path, method="PUT", body=dict(data, location="Student center"))
    assert visitor.call(search)[0][0]["location"] == "Student center"
    assert visitor.call(search)[0][0]["image"] == listing["image"]
    customer.call(path + "/visibility", 403, method="PATCH", body={"active": False})
    vendor.call(path + "/visibility", method="PATCH", body={"active": False})
    assert not visitor.call(search)[0]
    visitor.call(listing["image"], 404)
    vendor.call(listing["image"])
    assert vendor.call("/api/my/listings")[0][0]["active"] is False
    vendor.call(path + "/visibility", method="PATCH", body={"active": True})
    assert len(visitor.call(search)[0]) == 1
    second, _ = vendor.call(
        "/api/listings",
        201,
        method="POST",
        body=dict(data, title="Campus Calculus", duration_minutes=60, photo=upload),
    )
    other_path = f"/api/listings/{second['id']}"
    starts_at = datetime.now(timezone.utc) + timedelta(hours=20)

    def add_slot(service, start):
        return vendor.call(
            "/api/my/availability",
            201,
            method="POST",
            body={"listing_id": service, "starts_at": start.isoformat()},
        )[0]

    slot = add_slot(listing["id"], starts_at)
    assert not visitor.call(other_path + "/availability")[0]
    overlapping = add_slot(second["id"], starts_at + timedelta(minutes=10))
    alternate = add_slot(listing["id"], starts_at + timedelta(minutes=90))
    assert visitor.call(path + "/availability")[0][0]["id"] == slot["id"]
    booking_body = {"listing_id": listing["id"], "slot_id": slot["id"]}
    customer.call("/api/bookings", 403, method="POST", body=booking_body)
    customer.call(
        "/api/auth/verify-email", method="POST", body={"token": customer_token}
    )
    customer.call("/api/me/business", 400, method="POST", body={"business_name": "  "})
    business, _ = customer.call(
        "/api/me/business", method="POST", body={"business_name": " Demo Studio "}
    )
    assert (
        business["role"] == "vendor"
        and business["id"] == customer_id
        and business["email_verified"]
    )
    retry, _ = customer.call(
        "/api/me/business", method="POST", body={"business_name": "Different Studio"}
    )
    assert retry["business_name"] == "Demo Studio"
    assert [
        person["id"] for person in visitor.call("/api/users?search=demo+studio")[0]
    ] == [customer_id]
    assert (
        visitor.call(f"/api/vendors/{customer_id}")[0]["vendor"]["business_name"]
        == "Demo Studio"
    )
    booking, _ = customer.call("/api/bookings", 201, method="POST", body=booking_body)
    customer.call("/api/bookings", 409, method="POST", body=booking_body)
    customer.call(
        "/api/bookings",
        409,
        method="POST",
        body={"listing_id": second["id"], "slot_id": overlapping["id"]},
    )
    assert not visitor.call(other_path + "/availability")[0]
    assert booking["ends_at"] > booking["starts_at"]
    booking_path = f"/api/bookings/{booking['id']}"
    vendor.call(booking_path, method="PATCH", body={"status": "confirmed"})
    vendor.call(booking_path, 409, method="PATCH", body={"status": "completed"})
    assert customer.call("/api/my/bookings")[0][0]["status"] == "confirmed"
    assert [row["id"] for row in customer.call(booking_path + "/availability")[0]] == [
        alternate["id"]
    ]
    moved, _ = customer.call(
        booking_path + "/reschedule", method="PATCH", body={"slot_id": alternate["id"]}
    )
    assert moved["status"] == "requested" and moved["id"] == booking["id"]
    assert [row["id"] for row in visitor.call(path + "/availability")[0]] == [
        slot["id"]
    ]
    vendor.call(booking_path, method="PATCH", body={"status": "confirmed"})
    worker = """
import json, sys
from mail_worker import deliver_due, queue_reminders
def capture(*message):
    with open(sys.argv[1], 'a') as outbox:
        outbox.write(json.dumps(message) + chr(10))
queue_reminders()
queue_reminders()
assert not deliver_due(capture)
assert not deliver_due(capture)
"""
    subprocess.run(
        [sys.executable, "-c", worker, str(outbox)],
        cwd=BACKEND,
        env=dict(os.environ, DATABASE_URL=f"sqlite:///{database}"),
        check=True,
    )
    messages = [json.loads(line) for line in outbox.read_text().splitlines()]
    assert sum(len(row) == 3 and "reminder" in row[1] for row in messages) == 2
    assert sum(len(row) == 3 and "confirmed" in row[1] for row in messages) == 4
    with sqlite3.connect(database) as connection:
        connection.execute(
            "UPDATE bookings SET starts_at = datetime('now', '-1 day') WHERE id = ?",
            (booking["id"],),
        )
    vendor.call(booking_path, method="PATCH", body={"status": "completed"})
    customer.call(
        booking_path + "/review",
        201,
        method="POST",
        body={"rating": 5, "comment": "Great session"},
    )
    customer.call(booking_path + "/review", 409, method="POST", body={"rating": 5})
    assert visitor.call(f"/api/vendors/{verified['id']}/reviews")[0][0]["rating"] == 5
    assert customer.call("/api/my/notifications")[0][0]["message"].endswith(
        "completed."
    )
    customer.call(
        "/api/reports",
        201,
        method="POST",
        body={
            "kind": "listing",
            "target_id": listing["id"],
            "reason": "Example pilot report",
        },
    )
    vendor.call("/api/moderation/reports", 403)
    reports, _ = customer.call("/api/moderation/reports")
    customer.call(
        f"/api/moderation/reports/{reports[0]['id']}",
        204,
        method="PATCH",
        body={"action": "hide"},
    )
    visitor.call(path + "/availability", 404)
    vendor.call(path + "/visibility", 403, method="PATCH", body={"active": True})
    vendor.call(path, 204, method="DELETE")
    vendor.call(other_path, 204, method="DELETE")
    assert not vendor.call("/api/my/listings")[0]
    assert not visitor.call(search)[0]

    unknown, _ = visitor.call(
        "/api/auth/password-reset/request",
        202,
        method="POST",
        body={"email": "unknown@lion.lmu.edu"},
    )
    known, _ = visitor.call(
        "/api/auth/password-reset/request",
        202,
        method="POST",
        body={"email": credentials["email"]},
    )
    assert known == unknown
    for _ in range(30):
        address, reset_token, *kind = json.loads(outbox.read_text().splitlines()[-1])
        if kind == ["reset"]:
            break
        time.sleep(0.05)
    assert kind == ["reset"] and address == credentials["email"]
    reset = {"token": reset_token, "password": "A-new-demo-password123"}
    visitor.call("/api/auth/password-reset/complete", 204, method="POST", body=reset)
    visitor.call("/api/auth/password-reset/complete", 400, method="POST", body=reset)
    vendor.call("/api/me", 401)
    vendor.call("/api/auth/login", 401, method="POST", body=credentials)
    vendor.call(
        "/api/auth/login",
        method="POST",
        body=dict(credentials, password=reset["password"]),
    )

    customer.call(
        "/api/reports",
        201,
        method="POST",
        body={
            "kind": "profile",
            "target_id": verified["id"],
            "reason": "Hide this test profile",
        },
    )
    reports, _ = customer.call("/api/moderation/reports")
    report = next(row for row in reports if row["kind"] == "profile")
    customer.call(
        f"/api/moderation/reports/{report['id']}",
        204,
        method="PATCH",
        body={"action": "hide"},
    )
    assert not visitor.call("/api/users?search=demo+vendor")[0]
    visitor.call(f"/api/users/{verified['id']}", 404)
    visitor.call(vendor_follow_path, 404)
    assert customer.call(follow_path)[0]["following"] == 0


def main():
    with tempfile.TemporaryDirectory() as folder, socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        origin = f"http://127.0.0.1:{port}"
        database = Path(folder) / "smoke.db"
        outbox = Path(folder) / "outbox.jsonl"
        env = dict(
            os.environ,
            DATABASE_URL=f"sqlite:///{database}",
            SECRET_KEY="disposable-smoke-test-key",
            COOKIE_SECURE="0",
            MODERATOR_EMAILS="demo-customer@lion.lmu.edu",
        )
        # Replace only email transport in this child process. The API still generates,
        # expires, and consumes real verification tokens.
        boot = """
import json
import sys
import uvicorn
import main

def capture_mail(address, token, *kind):
    with open(sys.argv[2], 'a', encoding='utf-8') as outbox:
        outbox.write(json.dumps([address, token, *kind]) + chr(10))

main.send_verification = capture_mail
main.send_password_reset = lambda address, token: capture_mail(address, token, 'reset')
uvicorn.run('demo:app', fd=int(sys.argv[1]), access_log=False)
"""
        with subprocess.Popen(
            [sys.executable, "-c", boot, str(listener.fileno()), str(outbox)],
            cwd=BACKEND,
            env=env,
            pass_fds=(listener.fileno(),),
        ) as server:
            try:
                for _ in range(100):
                    if server.poll() is not None:
                        raise RuntimeError("Demo server exited during startup")
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                            break
                    except OSError:
                        time.sleep(0.05)
                else:
                    raise RuntimeError("Could not connect to the demo server")
                check_app(origin, database, outbox)
            finally:
                server.terminate()
    print(
        "Demo smoke checks passed for auth, profiles, service schedules, booking mail, moderation, and password reset."
    )


if __name__ == "__main__":
    main()
