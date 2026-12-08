# Campus Marketplace

## Features
- Responsive customer storefront with search, category filters, campus filters, and listing details
- LMU student registration and school mailbox verification by email link
- JWT authentication, password hashing, customer/vendor roles
- Customer and vendor profile photos, vendor storefront editor, and vendor dashboard
- Create, edit, hide, and delete vendor listings
- Service-specific availability, durations, overlap checks, and appointment rescheduling
- Vendor request inbox and appointment emails, including reminders
- Public ratings and reviews from completed appointments
- In-app notifications and a moderator queue for reported listings, profiles, and reviews
- SQLite persistence with SQLAlchemy; PostgreSQL supported via DATABASE_URL and a PostgreSQL driver
- Six clearly labeled example listings shown in the frontend to illustrate the intended marketplace; they are not real vendors and cannot be edited

## Run backend

Requires Python 3.10+.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

## Run frontend

Requires Node.js 20+.

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Keep both terminals running.

## Run the built demo

From `campus-marketplace`, with the dependencies installed:

```bash
cd frontend
npm run build
cd ../backend
.venv/bin/python -m uvicorn demo:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. This serves the built UI and the API from one
origin. Use this in place of the two development servers for a local demo.
Set `DATABASE_URL` to a separate SQLite file if you want to rehearse with
disposable accounts and listings. The built demo API docs are at
http://127.0.0.1:8000/api/docs.

After building the frontend, run `.venv/bin/python tests/smoke.py` from
`backend`. It starts its own local server and temporary database and checks
asset delivery, signup, login, password reset, school email verification,
profile photos, listing management, scheduling, reminders, reviews, and moderation.
The test captures mail locally without contacting an SMTP relay.

## Authentication

React posts JSON to `/api/auth/register` or `/api/auth/login`. Vite strips
`/api` and forwards the request to FastAPI on port 8000. Both endpoints return
`{ "user": ... }` and set an HttpOnly, SameSite=Lax session cookie. React
checks `/api/me` after sign-in and on page load. Logging out clears the
browser's cookie through `POST /api/auth/logout`.

**Remember me on this device** keeps the session for up to seven days. Leave it
unchecked on shared computers. An unchecked session uses a browser-session
cookie with an eight-hour server-side expiry. Browser session restore can
bring back session cookies, so use **Log out** when finished on a shared device.
Chrome's password-saving prompt is controlled by Google Password Manager
settings. [Chrome Help](https://support.google.com/chrome/answer/6197437?hl=en)

Existing users will need to sign in once to replace the old browser-storage
session. For an HTTPS deployment, serve the frontend and `/api` from the same
origin and set `COOKIE_SECURE=1` when TLS terminates at a reverse proxy.

### School email delivery

To test school email verification locally without an SMTP relay, start the
backend from `backend` with the virtual environment activated:

```bash
LOCAL_EMAIL_VERIFICATION=1 PUBLIC_APP_URL=http://localhost:5173 uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open the frontend at `http://localhost:5173`, sign in, and select **Send
verification email** in **My m4rk3t**. Copy the verification link from the backend
terminal into the same browser and select **Confirm school email**. This setting
is for private local testing. The terminal link grants verification for the
signed-in account, so keep it private. Leave this setting off for hosted use.

New signups are open to LMU students with a `@lion.lmu.edu` address. USC and
UCLA are marked coming soon. Existing accounts can still sign in and verify
their saved school address. Verification confirms mailbox access.

Configure the backend with `PUBLIC_APP_URL` (the URL users open in the
browser), `SMTP_HOST`, and `SMTP_FROM`. Set `SMTP_PORT` if your STARTTLS relay
uses a port other than 587. For an authenticated relay, supply
`SMTP_USERNAME` and `SMTP_PASSWORD` through the environment. Use HTTPS for
`PUBLIC_APP_URL` outside loopback development. For the local built demo, use
`http://127.0.0.1:8000`.

Signup sends a single-use link that expires after 30 minutes. Open it, sign
in to the same account if prompted, and select **Confirm school email** in
**My m4rk3t**. Request another link there if it expires or delivery fails. A
verified email is required to publish new services and request appointments.
The **Forgot password?** link in the login dialog sends verified accounts a
single-use reset link. After a successful reset, existing sessions expire.

## User manual and demo walkthrough

1. Register a **vendor** account with an LMU student mailbox you can access and a password of 8+ characters. Verify the school email.
2. Open **Vendor Studio**, edit your storefront profile, and select **Add a service**. Profile editing accepts a JPEG, PNG, or WebP photo up to 2 MB. Enter a listing title, description, category, price, and location. Leave **Show listing in marketplace** checked to publish immediately.
3. Open **Discover** to find your service by title, campus, and category. In **Vendor Studio**, use **Hide** to remove the service from discovery and **Publish** to restore it. Use the pencil to edit a service or the trash button to delete it. Existing appointments keep the service name they were booked under.
4. Set the duration of each listing in its edit form. In **Vendor Studio → Service availability**, choose a service and add one or more future start times. You can offer the same start on multiple services. A request reserves the full appointment interval across that vendor's services. Times created in older versions still appear as **Shared time** and can be removed and recreated for specific services.
5. Log out and register a **customer** account using a different LMU mailbox. Verify the email, find the live service, open its details, select the time, and send the request. Track the status in **My m4rk3t → My appointments**.
6. Sign back in as the vendor and open **Vendor Studio → Manage bookings**. **Needs your response** groups new requests. A customer can **Reschedule** an upcoming appointment by selecting a new time for that service. The change releases the previous time and returns the appointment to the vendor's queue for confirmation. Declines and cancellations also release future times.
7. After the appointment ends, the vendor can mark it complete. The customer can then post one rating and optional review. Use the bell to see in-app activity. Verified users can report listings, vendor profiles, or reviews from their public views.

## Scope and limitations
This is a development prototype. Use a unique password for this app. The example listing images load from Unsplash and require internet access. SQLite is the default database. Vendors handle payment independently.

## Hosted pilot checklist

The repository's root `render.yaml` defines a paid Render web service with a
persistent SQLite disk. In Render, create a Blueprint from this repository to
build the app and get a shared HTTPS URL. A new disk starts with an empty
database, so teammates create their accounts on the hosted app.

After Render assigns the URL, set `PUBLIC_APP_URL` on the service to that HTTPS
origin. Add the SMTP settings from **School email delivery** when your relay is
ready. Users can register and sign in before SMTP is configured. School email
verification is required to publish services and request appointments.

1. Build the frontend and run `uvicorn demo:app` behind an HTTPS reverse proxy so the UI and API share an origin. Put the database on persistent storage. Set a random `SECRET_KEY`, `COOKIE_SECURE=1`, `PUBLIC_APP_URL`, the SMTP variables, and `FRONTEND_ORIGINS` for the hosted origin. Configure request size limits and rate limits at the proxy. Startup adds fields to existing databases, so back up before upgrading and start one app instance first.
2. Set `MODERATOR_EMAILS` to a comma-separated list of verified team accounts. Those accounts see **Moderation** in the navigation and can dismiss reports or hide the reported content.
3. Schedule `.venv/bin/python mail_worker.py` from `backend` every five minutes with the same database and SMTP environment as the app. It delivers booking requests and status emails and queues reminders for confirmed appointments within the next 24 hours. Capture its output and alert on a nonzero exit. Delivery retries up to six times.
4. Point an uptime monitor at `/api/health`, which checks the database connection. Capture application and proxy errors in the host's log service. Run `.venv/bin/python pilot_ops.py check https://your-staging-origin` to check the hosted UI, assets, and database. Set `STAGING_SMOKE_EMAIL` and `STAGING_SMOKE_PASSWORD` for a disposable account to include secure cookie and session checks.
5. Schedule `.venv/bin/python pilot_ops.py backup /path/to/marketplace.db /backup/marketplace-YYYY-MM-DD.db` for SQLite. The command verifies integrity and refuses to overwrite a backup. Keep copies off the app host and confirm that a separate staging instance can open one. For PostgreSQL, use your host's database backups.
6. Verify delivery to an approved Lion Mail inbox before inviting students. In staging, exercise signup verification, reset, booking confirmation, rescheduling, cancellation, reminders, and moderation using test accounts.

## m4rk3t design update

The interface follows the supplied wireframes with Georgia serif typography and this palette:
`#780000`, `#C1121F`, `#FDF0D5`, `#003049`, and `#669BBC`.

Implemented screens include the landing page, login/sign-up dialogs, Discover with search and filters, My m4rk3t, public business profiles, service details, profile editing, and the vendor studio with service creation/editing. Navigation currently switches views inside the single-page app; these are not separate URL routes.

Registration supports an optional graduation year. Existing prototype databases receive an additive nullable graduation-year column on backend startup. Customers and vendors can edit their name and bio; vendors can also edit their business name.

Appointment times are entered and displayed in each user's local time and stored in UTC. On startup, SQLAlchemy creates the new availability, booking, and notification tables alongside existing users and listings. Notifications appear inside the app, and users can refresh the inbox and mark items as read. Example businesses are labeled and support visual exploration only.

Recommended next pages and supporting features:
- Followers, following, and notification preferences.
