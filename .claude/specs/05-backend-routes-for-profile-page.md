# Spec: Backend Routes for Profile Page

## Overview
Make `/profile` a real, data-backed page. Today `GET /profile` returns the placeholder string "Profile page — coming in Step 4", yet it is the redirect target after login and registration, so every signed-in user lands on plain text. This step implements the backend for that page: a login-required `/profile` route that loads the signed-in user's account details and a summary of their expenses (totals, per-category breakdown, recent expenses) from SQLite, and renders them in a `profile.html` template. It builds on Step 3 (sessions and `current_user`) and uses the `expenses` table created in Step 1, which is the first time that table is read by a route. It lays the groundwork (login-required guard and expense query helpers) that Steps 7–9 will reuse.

## Depends on
- Step 1 — Database setup (`users` and `expenses` tables, `get_db()`, seed data).
- Step 2 — Registration (users exist, werkzeug-hashed passwords).
- Step 3 — Login and logout (`session["user_id"]`, `get_current_user()`, `current_user` template variable).

## Routes
- `GET /profile` — render the profile page for the signed-in user: account info, expense summary, category breakdown and recent expenses. If not signed in, redirect to `/login` — logged-in

No other new routes. `/expenses/add`, `/expenses/<id>/edit` and `/expenses/<id>/delete` remain stubs (Steps 7–9) and must not be touched.

## Database changes
No schema changes. The existing `users` and `expenses` tables are sufficient.

New read-only helpers in `database/db.py` (DB logic must not live in routes). All take `user_id` and filter on it so a user can only ever see their own rows:
- `get_expense_summary(user_id)` — returns total spent (`SUM(amount)`, `0` when none), expense count, and the date of the most recent expense (or `None`).
- `get_category_breakdown(user_id)` — returns rows of `(category, total, count)` ordered by total descending.
- `get_recent_expenses(user_id, limit=10)` — returns the latest expenses (`id, amount, category, date, description`) ordered by `date DESC, id DESC`.

## Templates
- **Create:** `templates/profile.html` — extends `base.html`; sections for account details (name, email, member since), summary stats, category breakdown, and recent expenses table, each with an empty state when the user has no expenses.
- **Modify:** `templates/base.html` — navbar: add a "Profile" link (`url_for('profile')`) next to the user's name when signed in. Only if not already present.

## Files to change
- `app.py` — add a `login_required` decorator (redirects to `url_for("login")` when `get_current_user()` is `None`); implement `/profile` using the decorator and the new db helpers; import the new helpers
- `database/db.py` — add `get_expense_summary()`, `get_category_breakdown()`, `get_recent_expenses()`
- `templates/base.html` — Profile link in the signed-in navbar
- `static/css/style.css` — styles for the profile page only if reusing existing classes is not enough (CSS variables only). If the styles are substantial, put them in `static/css/profile.css` and load it via the `head` block instead

## Files to create
- `.claude/specs/05-backend-routes-for-profile-page.md` (this spec)
- `templates/profile.html`
- `tests/test_profile.py` — pytest-flask tests covering the checklist below
- `static/css/profile.css` — optional, see above

## New dependencies
No new dependencies.

## Behaviour rules
- `/profile` requires a signed-in user; anonymous visitors get a redirect (302) to `/login`, never a 200 or an error page
- If `session["user_id"]` points to a user that no longer exists, treat the visitor as signed out (already handled by `get_current_user()`)
- Amounts are shown with the rupee symbol and two decimals; dates as stored (`YYYY-MM-DD`) or a friendly format, consistently
- A user with no expenses sees zero totals and an empty-state message, not an error
- Expense data is strictly scoped to the signed-in user; another user's expenses must never appear
- The route only reads data; it must not modify the database
- The password hash must never be passed to or rendered in the template

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only (`?` placeholders), no f-strings in SQL
- Passwords hashed with werkzeug (no change here; never expose `password_hash`)
- Use CSS variables — never hardcode hex values
- All templates extend `base.html`
- Use `url_for()` for every internal link and redirect
- DB logic only in `database/db.py`; the route fetches data, renders the template, done
- Use `abort()` for HTTP errors, not bare strings; never return a raw string from `/profile`
- Do not implement other stub routes (add/edit/delete expense)
- Do not change the port (5001)

## Definition of done
- [ ] Visiting `/profile` while signed out redirects to `/login`
- [ ] Logging in as the seeded demo user (`demo@spendly.com` / `demo123`) lands on a rendered profile page, not placeholder text
- [ ] The page shows the user's name, email and member-since date
- [ ] For the demo user, total spent equals the sum of the 8 seeded expenses (₹374.64) and the count shows 8
- [ ] The category breakdown lists each seeded category with the correct total, highest total first
- [ ] The recent expenses list shows the newest expenses first with amount, category, date and description
- [ ] A newly registered user with no expenses sees zero totals and empty-state messages, with no errors
- [ ] A second user never sees the demo user's expenses
- [ ] The password hash does not appear anywhere in the page source
- [ ] The navbar shows a Profile link (via `url_for`) when signed in
- [ ] All SQL uses parameterised queries and lives in `database/db.py`
- [ ] `pytest` passes, including the new `tests/test_profile.py`
- [ ] App starts with `python app.py` on port 5001 with no errors; registration, login and logout still work
