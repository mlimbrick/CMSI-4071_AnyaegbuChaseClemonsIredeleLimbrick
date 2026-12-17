# Final product delivery

CMSI 4071 Senior Project I · Fall 2026 · m4rk3t Campus Marketplace

## Delivered application

m4rk3t provides an LMU marketplace for discovering student-run businesses, publishing service listings, following profiles, and arranging appointments. Customers can create a storefront on their existing account. Vendors can attach photos, publish or hide listings, define service-specific start times, and respond to appointment requests. Customers can request or reschedule appointments and review completed services. The app also supports in-app notices, queued appointment emails and reminders, and reporting and moderation.

The [user manual](../campus-marketplace/README.md) explains how to install the dependencies, build the frontend, launch locally, and demonstrate the application with sample accounts. The [SDL index](../README.md#software-development-library) lists the supplied documents. Source is under [campus-marketplace](../campus-marketplace).

## As-built design

These notes supplement the November architecture and detailed design baselines with implementation changes made for delivery.

| Component | Delivered behavior |
| --- | --- |
| Browser application | React and TypeScript render Discover, public profiles, account activity, appointment controls, and Vendor Studio. Vite produces the static bundle and proxies API calls during development. |
| API and authentication | FastAPI models validate inputs. SQLAlchemy persists records to SQLite by default. The server sends JWT sessions in HttpOnly cookies. School-email and reset tokens are single-use, expire, and are stored as digests. |
| Catalog and media | A vendor publishes a listing only after school verification and photo upload. Profile and listing photo content is stored separately as resized JPEG bytes. Discovery excludes hidden or moderated records. |
| Scheduling and reviews | Availability can belong to specific services, with older shared slots supported. Bookings store start and duration in UTC. Schedule checks serialize writes among participating accounts. A completed booking supports one customer review. |
| Follow, moderation, and notices | Follow rows identify the follower and followed account. Moderators can hide reported content. Notices are persisted, and the mail worker processes queued messages and reminders. |
| Execution | The built FastAPI demo serves the browser bundle and `/api` together. Render uses the Docker build with a mounted database disk. The local walkthrough uses loopback console verification. |

## Verification and scope

See the [test plan](Testing.md) for unit cases, HTTP smoke coverage, and requirements trace. The test suite uses a disposable SQLite database and a local mail fixture.

Delivery checks passed on macOS in a fresh temporary checkout using Python 3.12 and Node.js 25. The frontend installed from its lockfile and built successfully. All five unit tests and the HTTP smoke suite passed. A separate run of the documented launcher served the site on port 8000 and verified two sample accounts using the links printed in the terminal.

The delivered pilot supports LMU registration and service appointments. Product inventory and reservations, recurring schedules, integrated payments, delivery coordination, native apps, and real-time chat remain outside this release. The original requirements also include richer search and sorting, discount and notification preferences, data export and account deletion, and operational measures that the delivery does not fully implement or benchmark. Real inbox delivery and hosted worker scheduling require host-specific configuration.
