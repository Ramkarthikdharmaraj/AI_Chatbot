from fastapi.testclient import TestClient

from conftest import csrf, register


def test_website_documents_tokens_conversations_and_owner_isolation(app_factory):
    app = app_factory()
    config = {"name": "  hospital...", "primary_color": "#28B58D",
              "welcome_message": "Ask about our docs", "position": "bottom-right",
              "allowed_origins": ["https://hospital.example"]}
    with TestClient(app) as owner, TestClient(app) as other:
        register(owner)
        register(other, "other@example.com", "Other")
        alpha = owner.post("/documents/upload", files={"file": ("alpha.txt", b"alpha policy details")},
                           headers=csrf(owner)).json()
        beta = owner.post("/documents/upload", files={"file": ("beta.txt", b"beta ward details")},
                          headers=csrf(owner)).json()
        created = owner.post("/integrations", json=config, headers=csrf(owner))
        assert created.status_code == 201, created.text
        site = created.json()
        assert site["name"] == "Hospital"
        assert site["primary_color"] == "#28b58d"
        assert "api_key" in site
        site_id = site["id"]
        assert "api_key" not in owner.get(f"/integrations/{site_id}").json()
        assert other.get(f"/integrations/{site_id}").status_code == 404
        assert other.put(f"/integrations/{site_id}/documents", json={"document_ids": [alpha["id"]]},
                         headers=csrf(other)).status_code == 404
        assigned = owner.put(f"/integrations/{site_id}/documents",
                             json={"document_ids": [alpha["id"]]}, headers=csrf(owner))
        assert assigned.status_code == 200 and assigned.json()["document_ids"] == [alpha["id"]]

        denied = owner.get(f"/public/integrations/{site_id}/bootstrap", headers={"Origin": "https://evil.example"})
        assert denied.status_code == 403
        boot = owner.get(f"/public/integrations/{site_id}/bootstrap",
                         headers={"Origin": "https://hospital.example"})
        assert boot.status_code == 200, boot.text
        assert boot.headers["access-control-allow-origin"] == "https://hospital.example"
        assert "api_key" not in boot.text and "document_ids" not in boot.text
        token = boot.json()["token"]
        auth = {"Authorization": f"Bearer {token}"}
        first = owner.post("/public/chat/ask", json={"question": "alpha?"}, headers=auth)
        assert first.status_code == 200, first.text
        assert first.json()["sources"][0]["filename"] == "alpha.txt"
        conversation_id = first.json()["conversation_id"]
        repeated = owner.post("/public/chat/ask", json={"question": "alpha?", "conversation_id": conversation_id},
                              headers=auth)
        assert repeated.json()["cache_hit"] is True
        second = owner.post("/public/chat/ask", json={"question": "beta?", "conversation_id": conversation_id},
                            headers=auth)
        assert second.status_code == 200 and second.json()["found_in_documents"] is False
        assert len(owner.get(f"/public/chat/conversations/{conversation_id}/messages", headers=auth).json()) == 6
        assert owner.get(f"/integrations/{site_id}/conversations").json()[0]["id"] == conversation_id
        assert len(owner.get(f"/integrations/{site_id}/conversations/{conversation_id}/messages").json()) == 6
        assert other.get(f"/integrations/{site_id}/conversations").status_code == 404

        second_site = owner.post("/integrations", json={**config, "name": "Another site",
            "allowed_origins": ["https://other.example"]}, headers=csrf(owner)).json()
        owner.put(f"/integrations/{second_site['id']}/documents", json={"document_ids": [beta["id"]]},
                  headers=csrf(owner))
        other_token = owner.get(f"/public/integrations/{second_site['id']}/bootstrap",
                                headers={"Origin": "https://other.example"}).json()["token"]
        assert owner.post("/public/chat/ask", json={"question": "alpha?"},
                          headers={"Authorization": f"Bearer {other_token}"}).json()["sources"] == []
        assert owner.post("/public/chat/ask", json={"question": "beta?", "conversation_id": conversation_id},
                          headers={"Authorization": f"Bearer {other_token}"}).status_code == 404

        assert owner.post(f"/public/integrations/{site_id}/server-token",
                          headers={"Authorization": f"Bearer {site['api_key']}"}).status_code == 200
        owner.post(f"/integrations/{site_id}/rotate-key", headers=csrf(owner))
        assert owner.post(f"/public/integrations/{site_id}/server-token",
                          headers={"Authorization": f"Bearer {site['api_key']}"}).status_code == 401
        assert owner.post("/public/chat/ask", json={"question": "alpha?"}, headers=auth).status_code == 401
        assert owner.delete(f"/integrations/{site_id}", headers=csrf(owner)).status_code == 204
        assert owner.get(f"/public/integrations/{site_id}/bootstrap",
                         headers={"Origin": "https://hospital.example"}).status_code == 404


def test_all_owner_mode_follows_uploads_without_crossing_user_or_website_boundaries(app_factory):
    app = app_factory()
    config = {"name": "Documentation demo", "allowed_origins": ["https://demo.example"]}
    with TestClient(app) as owner, TestClient(app) as other:
        register(owner)
        register(other, "other@example.com", "Other")
        alpha = owner.post("/documents/upload", files={"file": ("alpha.txt", b"alpha owner guide")},
                           headers=csrf(owner)).json()
        foreign = other.post("/documents/upload", files={"file": ("foreign.txt", b"gamma from another account")},
                             headers=csrf(other)).json()
        site = owner.post("/integrations", json=config, headers=csrf(owner)).json()
        site_id = site["id"]
        assert site["document_access_mode"] == "selected"
        assert site["accessible_document_count"] == 0
        assert owner.put(f"/integrations/{site_id}", json={**config,
            "document_access_mode": "all_users"}, headers=csrf(owner)).status_code == 422
        assert other.put(f"/integrations/{site_id}", json={**config,
            "document_access_mode": "all_owner"}, headers=csrf(other)).status_code == 404
        assert owner.put(f"/integrations/{site_id}/documents", json={"document_ids": [foreign["id"]]},
                         headers=csrf(owner)).status_code == 404
        owner.put(f"/integrations/{site_id}/documents", json={"document_ids": [alpha["id"]]},
                  headers=csrf(owner))
        selected_token = owner.get(f"/public/integrations/{site_id}/bootstrap",
                                   headers={"Origin": "https://demo.example"}).json()["token"]
        selected_auth = {"Authorization": f"Bearer {selected_token}"}
        assert owner.post("/public/chat/ask", json={"question": "gamma?"},
                          headers=selected_auth).json()["sources"] == []

        updated = owner.put(f"/integrations/{site_id}", json={**config,
            "document_access_mode": "all_owner"}, headers=csrf(owner))
        assert updated.status_code == 200 and updated.json()["document_access_mode"] == "all_owner"
        assert updated.json()["accessible_document_count"] == 1
        assert owner.post("/public/chat/ask", json={"question": "alpha?"},
                          headers=selected_auth).status_code == 401
        assert owner.put(f"/integrations/{site_id}/documents", json={"document_ids": [alpha["id"]]},
                         headers=csrf(owner)).status_code == 409
        token = owner.get(f"/public/integrations/{site_id}/bootstrap",
                          headers={"Origin": "https://demo.example"}).json()["token"]
        auth = {"Authorization": f"Bearer {token}"}
        before = owner.post("/public/chat/ask", json={"question": "gamma?"}, headers=auth)
        assert before.status_code == 200 and before.json()["sources"] == []
        assert owner.post("/public/chat/ask", json={"question": "gamma?"},
                          headers=auth).json()["cache_hit"] is True

        own_gamma = owner.post("/documents/upload", files={"file": ("gamma.txt", b"gamma owner guide")},
                               headers=csrf(owner)).json()
        assert owner.get(f"/integrations/{site_id}").json()["accessible_document_count"] == 2
        after = owner.post("/public/chat/ask", json={"question": "gamma?"}, headers=auth)
        assert after.status_code == 200, after.text
        assert after.json()["cache_hit"] is False
        assert [source["document_id"] for source in after.json()["sources"]] == [own_gamma["id"]]
        assert after.json()["sources"][0]["filename"] == "gamma.txt"

        restricted = owner.post("/integrations", json={**config, "name": "Restricted demo"},
                                headers=csrf(owner)).json()
        owner.put(f"/integrations/{restricted['id']}/documents", json={"document_ids": [alpha["id"]]},
                  headers=csrf(owner))
        restricted_token = owner.get(f"/public/integrations/{restricted['id']}/bootstrap",
                                     headers={"Origin": "https://demo.example"}).json()["token"]
        assert owner.post("/public/chat/ask", json={"question": "gamma?"}, headers={
            "Authorization": f"Bearer {restricted_token}"}).json()["sources"] == []

        assert owner.delete(f"/documents/{own_gamma['id']}", headers=csrf(owner)).status_code == 204
        removed = owner.post("/public/chat/ask", json={"question": "gamma?"}, headers=auth)
        assert removed.status_code == 200 and removed.json()["sources"] == []
