# 10.0 Testing

Run the unit and smoke commands in the [user manual](../campus-marketplace/README.md#test-and-develop). Requirement numbers reference §5 of the [original requirements specification](Campus_Marketplace_Requirements_and_Initial_Schedule.pdf). Each trace lists the behavior covered by the named check. The [final report](Final%20Delivery%20Report.md) records scope gaps.

## 10.1 Unit test plan

Run Python's standard-library unittest runner against [test_units.py](../campus-marketplace/backend/tests/test_units.py). The tests exercise functions and input models without a network server. The backend schema initializes in an in-memory SQLite database.

### 10.1.1 Unit test descriptions

| ID | Check and expected result |
| --- | --- |
| U01 | A multi-byte password at the 72-byte limit passes. A longer one fails validation. |
| U02 | A free listing with a ten-minute duration passes. A negative price and a nine-minute duration fail. |
| U03 | A PNG is resized to JPEG with its aspect ratio preserved. Repeated encoding yields the same revision, and malformed input returns a 400 error. |
| U04 | An appointment spanning midnight ends at the expected UTC time. |
| U05 | A loopback verification link encodes token characters correctly. An insecure non-loopback origin raises an error. |

### 10.1.2 Unit requirements trace

| Requirements | Tests |
| --- | --- |
| §5.3.2.1.1 and §5.3.2.1.11, password rules shared by registration and reset | U01 |
| §5.3.2.2.8 and §5.3.2.3.3, price and duration validation | U02 |
| §5.3.2.2.9, listing image validation and processing | U03 |
| §5.3.2.3.3, duration used in appointment end time | U04 |
| §5.3.2.1.3 and §5.3.4.3, verification URL and external configuration | U05 |

## 10.2 Integration test plan

Build the frontend, then run [smoke.py](../campus-marketplace/backend/tests/smoke.py). It launches the built frontend and backend together on a loopback port, opens separate cookie sessions, and starts with a temporary SQLite database. The test mail capture replaces the delivery transport. The API generates and validates its normal tokens. The suite fails on an unexpected HTTP response or a failed assertion.

### 10.2.1 Integration test descriptions

| ID | Procedure and expected result |
| --- | --- |
| I01 | Load the built page, its JavaScript asset, and the health route. The app returns the correct content and the database check succeeds. |
| I02 | Register, verify, log in, log out, and reset a password. Exercise duplicate or invalid registration, an expired verification link, and reuse of a reset token. The account and session rules apply. |
| I03 | Discover accounts by name and campus, create a storefront, and follow or unfollow a profile twice. Counts stay consistent, and public profiles omit email addresses. |
| I04 | Upload a profile photo and service photo, save a draft, reject publishing without a service photo, publish, search, edit, hide, republish, and delete. Public access tracks listing visibility. |
| I05 | Offer service-specific times, request an appointment, reject overlapping requests, confirm and reschedule. The original time is released and the updated request returns to pending. |
| I06 | Complete an appointment, submit one review, and reject a second review. Verify notifications, mail delivery through the fixture, and reminder deduplication. |
| I07 | Submit a report and resolve it using the moderator account. Public reads exclude the hidden listing or profile. |
| M01 | Follow the user manual in a browser using two local demo accounts. Confirm the signup links, service image, follow control, appointment status, and narrow-screen navigation. |

### 10.2.2 Integration requirements trace

| Requirements | Checks |
| --- | --- |
| §5.3.4.1 and §5.5, health and execution environment | I01, M01 |
| §5.3.2.1.1–1.8 and §5.3.2.1.10–1.12, identity, verification, login, logout, reset, storefront activation | I02, I03, M01 |
| §5.3.2.2.4, .9, .12–.16, .20–.22, listing lifecycle, discovery, portfolio, and following | I03, I04, M01 |
| §5.3.2.3.3, .5, .7, .9–.11, .13, .16–.17 and §5.3.3.6, appointment lifecycle and overlap prevention | I05, M01 |
| §5.3.2.4.1, .3–.4, .12–.14, reviews, notices, and reminders | I06 |
| §5.3.2.4.7–.9, reporting and moderation | I07 |
