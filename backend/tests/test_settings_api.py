from app.llm.service import effort_options

VALID = {
    "answer_model": "claude-sonnet-5-5",
    "translate_model": "claude-haiku-5-5",
    "answer_level": "hard",
    "natural_speech_level": "light",
}


def test_returns_defaults_from_configuration(client):
    data = client.get("/api/settings").json()["data"]

    assert data == {
        "answer_model": "claude-haiku-5-5",
        "translate_model": "claude-haiku-5-5",
        "answer_level": "medium",
        "natural_speech_level": "medium",
    }


def test_saves_and_returns_updated_settings(client):
    assert client.put("/api/settings", json=VALID).status_code == 200

    assert client.get("/api/settings").json()["data"] == VALID


def test_rejects_unknown_level_and_malformed_model(client):
    assert client.put("/api/settings", json={**VALID, "answer_level": "extreme"}).status_code == 422
    assert client.put("/api/settings", json={**VALID, "answer_model": "bad model!"}).status_code == 422
    assert client.put("/api/settings", json={**VALID, "extra": 1}).status_code == 422
    assert client.put("/api/settings", json={**VALID, "natural_speech_level": "max"}).status_code == 422


def test_lists_models_from_llm(client):
    assert client.get("/api/models").json()["data"] == ["claude-haiku-5-5", "claude-opus-5-5"]


def test_effort_is_sent_only_to_models_that_accept_it():
    assert effort_options("claude-opus-5-5", "low") == {"output_config": {"effort": "low"}}
    assert effort_options("claude-fable-5-2", "low") == {"output_config": {"effort": "low"}}
    assert effort_options("claude-sonnet-4-6", "low") == {"output_config": {"effort": "low"}}
    assert effort_options("claude-haiku-4-5-20251001", "low") == {}
    assert effort_options("claude-sonnet-4-5-20250929", "low") == {}
    assert effort_options("claude-3-7-sonnet-20250219", "low") == {}
