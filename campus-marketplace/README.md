# m4rk3t installation and user manual

m4rk3t connects LMU students with student-run businesses. Customers can search for people and services, follow profiles, and request appointments. Vendors can create a storefront, publish photographed services, offer appointment times, and manage bookings.

## Install and run locally

The instructions below use macOS or Linux. Use Python 3.12, Node.js 22.12 or later with npm, Git, and a current web browser. Run `python3.12 --version`, `node --version`, `npm --version`, and `git --version` in Terminal to check your installations. The setup downloads dependencies from PyPI and npm. It uses a local SQLite database and a single server.

1. Open Terminal and clone the app branch. If you already have the repository and are on `codex/render-deployment`, go directly to the `campus-marketplace` directory.

   ```bash
   git clone --branch codex/render-deployment https://github.com/mlimbrick/CMSI-4071_AnyaegbuChaseClemonsIredeleLimbrick.git
   cd CMSI-4071_AnyaebguChaseClemonsIredeleLimbrick/campus-marketplace
   ```

   If GitHub asks for access, sign in with a GitHub account that has access to the repository. An extracted submission archive also works. Open its `campus-marketplace` directory in Terminal.

2. Install and build the frontend.

   ```bash
   cd frontend
   npm ci
   npm run build
   ```

3. Install the backend into an isolated Python environment.

   ```bash
   cd ../backend
   python3.12 -m venv .venv
   .venv/bin/python -m pip install -r requirements.txt
   ```

4. Start the app and leave the terminal open. The first run creates `backend/marketplace.db`, which stores local accounts, photos, listings, and bookings.

   ```bash
   LOCAL_EMAIL_VERIFICATION=1 PUBLIC_APP_URL=http://127.0.0.1:8000 \
     .venv/bin/python -m uvicorn demo:app --host 127.0.0.1 --port 8000
   ```

5. Open [http://127.0.0.1:8000](http://127.0.0.1:8000) in a browser on the same computer. The [health endpoint](http://127.0.0.1:8000/api/health) checks the backend and database. The [API reference](http://127.0.0.1:8000/api/docs) documents the available routes. Press **Ctrl+C** in Terminal to stop the server.

### Troubleshooting

- **No module named uvicorn**. Run step 3 from `backend`, then use `.venv/bin/python` to start the server.
- **Build the frontend before starting the demo**. Run step 2 again and confirm that `frontend/dist/index.html` exists.
- **Address already in use**. Stop the process on port 8000, or change both `PUBLIC_APP_URL` and `--port` to 8001 and open `http://127.0.0.1:8001`.
- **Verification link expired or missing**. While signed in, use **My m4rk3t → Send verification email**. Copy the latest link from the terminal running the server.
- **Old listings or accounts are still present**. Local records persist across restarts. For a separate walkthrough database, add `DATABASE_URL=sqlite:///./walkthrough.db` before `LOCAL_EMAIL_VERIFICATION=1` in step 4.
- **Frontend changes are missing**. Run `npm run build` from `frontend` again and refresh the browser.

## Demonstrate the app

Use two sample local accounts such as `market-vendor@lion.lmu.edu` and `market-customer@lion.lmu.edu`. Console verification lets you exercise the workflow without owning those inboxes. Use distinct passwords of at least eight characters and keep the terminal links private.

1. Choose **Sign up**. Register the vendor as **Student vendor**, provide a business name, and open **My m4rk3t**. Copy the school verification link printed in Terminal into the same browser. Select **Confirm school email**.
2. Open **Vendor Studio → Add a service**. Enter the title, description, price, duration, and location. Choose a JPEG, PNG, or WebP photo up to 2 MB and select **Publish to Discover**. **Save as hidden** keeps a draft in Vendor Studio.
3. In **Vendor Studio → Service availability**, select the service and add a future time. Confirm the listing appears in **Discover**. Use **Refresh services** if you already had Discover open.
4. Log out and sign up as the sample customer, then verify via the terminal link. Search for the vendor in **Discover → People**, open the profile, and select **Follow**. Select **Unfollow** to remove the connection.
5. Search for the service, open its details, choose the offered time, and request the appointment. Find it in **My m4rk3t → My appointments**. Customers who want to sell can select **Create a business** in My m4rk3t.
6. Sign back in as the vendor and use **Vendor Studio → Manage bookings** to confirm or decline the request. Customers can reschedule an upcoming appointment. Reviews become available after a completed appointment. Use the bell to view in-app notifications.

Example listings illustrate the marketplace. They cannot be booked. The local verification setting prints only signup verification links. Actual password-reset and appointment email delivery requires an SMTP configuration. The automated suite captures test mail locally.

## Test and develop

With the frontend built, run the following from `campus-marketplace/backend` on macOS or Linux:

```bash
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
.venv/bin/python tests/smoke.py
```

The smoke suite launches a temporary local server and tests against its own SQLite database. See [testing and requirements trace](../Assignments/Testing.md) for coverage and manual checks.

For frontend hot reload, run the backend in one terminal from `backend`:

```bash
LOCAL_EMAIL_VERIFICATION=1 PUBLIC_APP_URL=http://127.0.0.1:5173 \
  .venv/bin/python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Run `npm run dev` from `frontend` in another terminal and open [http://127.0.0.1:5173](http://127.0.0.1:5173). Vite forwards `/api` to port 8000.

## Hosted configuration

The repository's [Render Blueprint](../render.yaml) uses the [Dockerfile](Dockerfile) and a persistent SQLite disk. Hosted deployments should set a private `SECRET_KEY`, `COOKIE_SECURE=1`, an HTTPS `PUBLIC_APP_URL`, and the corresponding `FRONTEND_ORIGINS`. Leave `LOCAL_EMAIL_VERIFICATION` unset for hosted use.

- For live mail, set `SMTP_HOST` and `SMTP_FROM`, plus `SMTP_PORT` (defaults to 587) and, for authenticated relays, `SMTP_USERNAME` and `SMTP_PASSWORD`. Run `backend/mail_worker.py` periodically with the same database and mail configuration for queued appointment messages and reminders.
- For moderation, set `MODERATOR_EMAILS` to a comma-separated list of verified moderator accounts. Verified users can submit reports from public profiles, listings, or reviews.
- For SQLite backups, run `python pilot_ops.py backup SOURCE DESTINATION` from `backend` using the virtual environment. For a hosted health check, run `python pilot_ops.py check https://your-app-origin`.

See the [final delivery report](../Assignments/Final%20Delivery%20Report.md) for the delivered scope and remaining limitations.
