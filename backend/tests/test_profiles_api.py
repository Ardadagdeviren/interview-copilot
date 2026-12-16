PAYLOAD = {
    "name": "Backend Developer - X Şirketi",
    "cv": "5 yıl Python",
    "job_posting": "FastAPI",
    "company_info": "Fintech",
    "projects": "Ödeme servisi",
}


def _create(client, **overrides):
    response = client.post("/api/profiles", json={**PAYLOAD, **overrides})
    assert response.status_code == 201
    return response.json()["data"]


def test_creates_and_lists_profiles(client):
    created = _create(client)

    listed = client.get("/api/profiles").json()

    assert listed["success"] is True
    assert [item["id"] for item in listed["data"]] == [created["id"]]
    assert listed["data"][0]["cv"] == "5 yıl Python"


def test_rejects_blank_name(client):
    response = client.post("/api/profiles", json={**PAYLOAD, "name": "   "})

    assert response.status_code == 422


def test_updates_profile(client):
    created = _create(client)

    response = client.put(
        f"/api/profiles/{created['id']}", json={**PAYLOAD, "name": "Yeni ad"}
    )

    assert response.status_code == 200
    assert client.get(f"/api/profiles/{created['id']}").json()["data"]["name"] == "Yeni ad"


def test_deletes_profile(client):
    created = _create(client)

    assert client.delete(f"/api/profiles/{created['id']}").status_code == 200
    assert client.get(f"/api/profiles/{created['id']}").status_code == 404


def test_duplicates_profile_with_copy_suffix(client):
    created = _create(client)

    copy = client.post(f"/api/profiles/{created['id']}/duplicate").json()["data"]

    assert copy["id"] != created["id"]
    assert copy["name"] == "Backend Developer - X Şirketi (kopya)"
    assert copy["projects"] == created["projects"]


def test_duplicate_keeps_name_within_limit(client):
    created = _create(client, name="a" * 200)

    copy = client.post(f"/api/profiles/{created['id']}/duplicate").json()["data"]

    assert len(copy["name"]) == 200
    assert copy["name"].endswith("(kopya)")


def test_missing_profile_returns_error_envelope(client):
    for response in (
        client.get("/api/profiles/999"),
        client.put("/api/profiles/999", json=PAYLOAD),
        client.delete("/api/profiles/999"),
        client.post("/api/profiles/999/duplicate"),
    ):
        assert response.status_code == 404
        assert response.json() == {
            "success": False,
            "data": None,
            "error": "Profil bulunamadı",
        }


def test_health_identifies_the_service(client):
    """Masaüstü uygulaması portta gerçekten kendi backend'i mi var, buna bakar."""
    data = client.get("/api/health").json()["data"]

    assert data["service"] == "interview-copilot"


def test_health_reports_missing_keys(client):
    data = client.get("/api/health").json()["data"]

    assert data["stt_configured"] is False
    assert data["llm_configured"] is False


def test_accepts_field_at_max_length(client):
    from app.profiles.models import MAX_FIELD_LENGTH

    response = client.post("/api/profiles", json={**PAYLOAD, "cv": "a" * MAX_FIELD_LENGTH})

    assert response.status_code == 201


def test_rejects_field_over_max_length(client):
    from app.profiles.models import MAX_FIELD_LENGTH

    assert MAX_FIELD_LENGTH == 10_000
    response = client.post(
        "/api/profiles", json={**PAYLOAD, "projects": "a" * (MAX_FIELD_LENGTH + 1)}
    )

    assert response.status_code == 422


def test_lists_legacy_profile_longer_than_limit(client, settings):
    from app.db.database import connect

    with connect(settings.db_path) as connection:
        connection.execute(
            "INSERT INTO profiles (name, cv, job_posting, company_info, projects)"
            " VALUES (?, ?, '', '', '')",
            ("Eski profil", "a" * 50_000),
        )

    response = client.get("/api/profiles")

    assert response.status_code == 200
    assert len(response.json()["data"][0]["cv"]) == 50_000


def test_duplicates_legacy_profile_longer_than_limit(client, settings):
    from app.db.database import connect

    with connect(settings.db_path) as connection:
        cursor = connection.execute(
            "INSERT INTO profiles (name, cv, job_posting, company_info, projects)"
            " VALUES (?, ?, '', '', '')",
            ("Eski profil", "a" * 50_000),
        )
        legacy_id = cursor.lastrowid

    response = client.post(f"/api/profiles/{legacy_id}/duplicate")

    assert response.status_code in (200, 201)
    assert len(response.json()["data"]["cv"]) == 50_000
