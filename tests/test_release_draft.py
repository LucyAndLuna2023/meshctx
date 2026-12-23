"""Exercise the draft API offline, including a lost tag between edits."""
import io
import sys

import pytest

from tools import publish_release as publish


@pytest.mark.parametrize("change", ["none", "draft_tag", "git_ref", "asset", "body"])
def test_manifest_and_publish_keep_tag(monkeypatch, change):
    sha, digest = "a" * 40, "b" * 64
    tag = "v1.2.3"
    data = {"id": 10, "tag_name": tag, "draft": True, "published_at": None,
            "body": f"{tag} {sha}", "assets": [
                {"name": "app", "id": 1, "state": "uploaded", "size": 30, "digest": "sha256:" + digest},
                {"name": "app.sha256", "id": 2, "state": "uploaded", "size": 70}]}
    requests = []
    state = dict(data)

    def api(path, tok, method="GET", body=None):
        assert path.endswith("/releases/10")
        if method == "PATCH":
            requests.append(body)
            state.update(body)
            if body.get("draft") is False:
                state["published_at"] = "today"
            elif change == "draft_tag":
                state["tag_name"] = "untagged-123"
            elif change == "asset":
                state["assets"] = [dict(x, id=x["id"] + 1) for x in data["assets"]]
            elif change == "body":
                state["body"] = data["body"]
        return 200, dict(state)

    monkeypatch.setattr(publish, "find_draft", lambda *args: data)
    monkeypatch.setattr(publish, "tag_sha", lambda *args: "c" * 40 if change == "git_ref" and requests else sha)
    monkeypatch.setattr(publish, "_req", api)
    monkeypatch.setattr(publish.urllib.request, "urlopen", lambda request: io.BytesIO(digest.encode()))
    monkeypatch.setenv("GITHUB_TOKEN", "test-only")
    monkeypatch.setattr(sys, "argv", ["publish", "--tag", tag, "--expect-assets", "2", "--apply"])
    result = publish.main()
    assert all(body.get("tag_name") == tag for body in requests)
    assert requests[0]["draft"] is True
    if change == "none":
        assert result == 0
        assert len(requests) == 2 and not state["draft"]
    else:
        assert result != 0
        assert len(requests) == 1 and state["draft"]


def test_release_body_only_normalizes_newlines():
    assert publish.same_body("a\r\nb", "a\nb")
    assert not publish.same_body("a\nb", "a\nb ")


def test_late_digest_must_not_mask_a_replaced_file(monkeypatch):
    asset = dict(name="app", id=1, state="uploaded", size=30, digest=None)
    rel = dict(id=10, tag_name="v1.2.3", draft=True, body="text", assets=[asset])
    fresh = {**rel, "assets": [dict(asset, digest="sha256:" + "b" * 64)]}
    monkeypatch.setattr(publish.time, "sleep", lambda _: None)
    monkeypatch.setattr(publish, "_req", lambda *args: (200, fresh))
    assert publish.wait_for_digests(rel, "/release", "") == fresh
    fresh["assets"][0]["id"] = 2
    assert publish.wait_for_digests(rel, "/release", "") is None
    monkeypatch.setattr(publish, "_req", lambda *args: (200, rel))
    assert publish.wait_for_digests(rel, "/release", "") is None
