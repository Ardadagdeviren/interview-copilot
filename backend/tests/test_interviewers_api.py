PAYLOAD = {
    "name": "Sarah - Acme",
    "title": "Engineering Manager",
    "company": "Acme",
    "position": "Backend Developer",
    "company_info": "Fintech",
    "job_posting": "Python, FastAPI",
    "notes": "Ask about payments",
    "style": "challenging",
    "question_count": 6,
    "voice": "aura-2-apollo-en",
}


def _create(client, **overrides):
    response = client.post("/api/interviewers", json={**PAYLOAD, **overrides})
    assert response.status_code == 201
    return response.json()["data"]


def test_creates_and_lists_interviewers(client):
    created = _create(client)

    listed = client.get("/api/interviewers").json()

    assert listed["success"] is True
    assert [item["id"] for item in listed["data"]] == [created["id"]]
    assert listed["data"][0] | PAYLOAD == listed["data"][0]


def test_applies_defaults_for_optional_fields(client):
    created = client.post("/api/interviewers", json={"name": "Basic"}).json()["data"]

    assert created["style"] == "friendly"
    assert created["question_count"] == 8
    assert created["voice"] == "aura-2-thalia-en"


def test_interviewers_are_separate_from_candidate_profiles(client):
    _create(client)

    assert client.get("/api/profiles").json()["data"] == []


def test_rejects_invalid_values(client):
    for overrides in (
        {"name": "  "},
        {"question_count": 2},
        {"question_count": 21},
        {"voice": "robot"},
        {"style": "rude"},
        {"unknown": "x"},
    ):
        response = client.post("/api/interviewers", json={**PAYLOAD, **overrides})
        assert response.status_code == 422, overrides


def test_updates_interviewer(client):
    created = _create(client)

    response = client.put(
        f"/api/interviewers/{created['id']}", json={**PAYLOAD, "style": "formal"}
    )

    assert response.status_code == 200
    fetched = client.get(f"/api/interviewers/{created['id']}").json()["data"]
    assert fetched["style"] == "formal"


def test_deletes_interviewer(client):
    created = _create(client)

    assert client.delete(f"/api/interviewers/{created['id']}").status_code == 200
    assert client.get(f"/api/interviewers/{created['id']}").status_code == 404


def test_duplicates_interviewer_with_copy_suffix(client):
    created = _create(client)

    copy = client.post(f"/api/interviewers/{created['id']}/duplicate").json()["data"]

    assert copy["id"] != created["id"]
    assert copy["name"] == "Sarah - Acme (kopya)"
    assert copy["voice"] == created["voice"]


def test_missing_interviewer_returns_404_envelope(client):
    for response in (
        client.get("/api/interviewers/999"),
        client.put("/api/interviewers/999", json=PAYLOAD),
        client.delete("/api/interviewers/999"),
        client.post("/api/interviewers/999/duplicate"),
    ):
        assert response.status_code == 404
        assert response.json() == {
            "success": False,
            "data": None,
            "error": "Mülakatçı bulunamadı",
        }
