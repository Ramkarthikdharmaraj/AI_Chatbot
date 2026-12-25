from fastapi.testclient import TestClient

from conftest import csrf, register


def test_read_only_share_and_owner_session_actions(app_factory):
    app = app_factory()
    with TestClient(app) as owner, TestClient(app) as viewer, TestClient(app) as stranger:
        register(owner)
        recipient = register(viewer, "viewer@example.com", "Viewer")
        register(stranger, "stranger@example.com", "Stranger")
        answer = owner.post("/ask", json={"question": "What is in the documents?"}, headers=csrf(owner))
        assert answer.status_code == 200
        session_id = answer.json()["session_id"]
        assert viewer.get(f"/sessions/{session_id}").status_code == 404
        assert stranger.get(f"/sessions/{session_id}/messages").status_code == 404

        shared = owner.post(f"/sessions/{session_id}/shares", json={"email": "VIEWER@example.com"},
                            headers=csrf(owner))
        assert shared.status_code == 201
        assert shared.json()["id"] == recipient["id"]
        summary = viewer.get(f"/sessions/{session_id}").json()
        assert summary["view_only"] is True
        assert summary["message_count"] == 2
        assert len(viewer.get(f"/sessions/{session_id}/messages").json()) == 2
        assert [item["id"] for item in viewer.get("/sessions").json()] == [session_id]
        assert viewer.patch(f"/sessions/{session_id}", json={"title": "No"}, headers=csrf(viewer)).status_code == 403
        assert viewer.delete(f"/sessions/{session_id}", headers=csrf(viewer)).status_code == 403
        assert viewer.post("/ask", json={"question": "Can I reply?", "session_id": session_id},
                           headers=csrf(viewer)).status_code == 403
        assert viewer.post(f"/sessions/{session_id}/shares", json={"email": "stranger@example.com"},
                           headers=csrf(viewer)).status_code == 403
        assert viewer.get(f"/sessions/{session_id}/shares").status_code == 403
        assert stranger.get(f"/sessions/{session_id}").status_code == 404

        renamed = owner.patch(f"/sessions/{session_id}", json={"title": "  Hospital overview  "},
                              headers=csrf(owner))
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "Hospital overview"
        assert viewer.get(f"/sessions/{session_id}").json()["title"] == "Hospital overview"
        assert owner.get(f"/sessions/{session_id}/shares").json()[0]["id"] == recipient["id"]
        assert owner.delete(f"/sessions/{session_id}/shares/{recipient['id']}", headers=csrf(owner)).status_code == 204
        assert viewer.get(f"/sessions/{session_id}/messages").status_code == 404
        assert owner.delete(f"/sessions/{session_id}", headers=csrf(owner)).status_code == 204
        assert owner.get(f"/sessions/{session_id}").status_code == 404
