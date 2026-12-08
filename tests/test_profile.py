import pytest

import database.db as db

DEMO = {"email": "demo@spendly.com", "password": "demo123"}
OTHER = {"name": "Other Person", "email": "other@example.com", "password": "password123"}


def login(client, email, password, follow=False):
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=follow,
    )


def register_and_login(client):
    client.post("/register", data=OTHER)
    return login(client, OTHER["email"], OTHER["password"])


def demo_login(client):
    return login(client, DEMO["email"], DEMO["password"])


def user_id(email):
    return db.get_user_by_email(email)["id"]


def add_expense_row(uid, amount, category, day, description):
    conn = db.get_db()
    try:
        with conn:
            conn.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (uid, amount, category, day, description),
            )
    finally:
        conn.close()


def expense_count():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM expenses").fetchone()[0]
    finally:
        conn.close()


def test_profile_requires_login(client):
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_profile_with_stale_session_redirects(client):
    with client.session_transaction() as sess:
        sess["user_id"] = 999999
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_demo_login_lands_on_rendered_profile(client):
    response = demo_login(client)
    assert response.headers["Location"].endswith("/profile")
    page = client.get("/profile")
    text = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "Demo User" in text
    assert "demo@spendly.com" in text
    assert "coming in Step 4" not in text


def test_profile_shows_member_since(client):
    demo_login(client)
    text = client.get("/profile").get_data(as_text=True)
    assert "Member since" in text
    created = db.get_user_by_email(DEMO["email"])["created_at"]
    assert created[:4] in text  # the year of the formatted date


def test_demo_summary_total_and_count(client):
    demo_login(client)
    text = client.get("/profile").get_data(as_text=True)
    assert "₹374.64" in text
    summary = db.get_expense_summary(user_id(DEMO["email"]))
    assert summary["count"] == 8
    assert summary["total"] == pytest.approx(374.64)


def test_category_breakdown_ordered_desc(client):
    breakdown = db.get_category_breakdown(user_id(DEMO["email"]))
    totals = [row["total"] for row in breakdown]
    assert totals == sorted(totals, reverse=True)
    assert breakdown[0]["category"] == "Bills"
    assert sum(totals) == pytest.approx(374.64)

    demo_login(client)
    text = client.get("/profile").get_data(as_text=True)
    positions = [text.index(f">{row['category']}<") for row in breakdown]
    assert positions == sorted(positions)


def test_recent_expenses_order_limit_and_fields(client):
    uid = user_id(DEMO["email"])
    recent = db.get_recent_expenses(uid)
    dates = [row["date"] for row in recent]
    assert dates == sorted(dates, reverse=True)
    assert set(recent[0]) == {"id", "amount", "category", "date", "description"}

    add_expense_row(uid, 1.0, "Food", "2099-01-01", "tie first")
    add_expense_row(uid, 2.0, "Food", "2099-01-01", "tie second")
    top = db.get_recent_expenses(uid, limit=2)
    assert [row["description"] for row in top] == ["tie second", "tie first"]
    assert len(db.get_recent_expenses(uid)) == 10


def test_new_user_empty_state(client):
    register_and_login(client)
    response = client.get("/profile")
    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "₹0.00" in text
    assert "No expenses yet" in text
    assert "haven't added any expenses" in text
    summary = db.get_expense_summary(user_id(OTHER["email"]))
    assert summary == {"total": 0, "count": 0, "latest_date": None}


def test_second_user_does_not_see_other_expenses(client):
    client.post("/register", data=OTHER)
    add_expense_row(user_id(OTHER["email"]), 77.0, "Other", "2026-01-05", "unique-other-item")
    login(client, OTHER["email"], OTHER["password"])
    text = client.get("/profile").get_data(as_text=True)
    assert "unique-other-item" in text
    assert "Electricity bill" not in text
    assert "₹374.64" not in text


def test_password_hash_not_in_page(client):
    demo_login(client)
    text = client.get("/profile").get_data(as_text=True)
    password_hash = db.get_user_by_email(DEMO["email"])["password_hash"]
    assert password_hash not in text
    assert "scrypt:" not in text
    assert "pbkdf2:" not in text


def test_navbar_profile_link_only_when_signed_in(client):
    assert 'href="/profile"' not in client.get("/login").get_data(as_text=True)
    demo_login(client)
    assert 'href="/profile"' in client.get("/terms").get_data(as_text=True)


def test_profile_get_does_not_modify_expenses(client):
    demo_login(client)
    before = expense_count()
    client.get("/profile")
    assert expense_count() == before


def test_helpers_treat_user_id_as_data(client):
    assert db.get_expense_summary("1 OR 1=1")["count"] == 0
    assert db.get_category_breakdown("1 OR 1=1") == []
    assert db.get_recent_expenses("1 OR 1=1") == []
