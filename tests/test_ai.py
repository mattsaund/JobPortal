"""Sign in with ChatGPT and the Responses API loop, against a mock OpenAI. Nothing here reaches the network."""
import asyncio
import base64
import json
import os
import time
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from jobportal.ai import client as ai, providers, signin, webfetch
from jobportal.core import bus, db


def jwt(claims: dict) -> str:
    """An unsigned JWT holding these claims, as the fake token endpoint hands out."""
    enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()  # noqa: E731
    return f"{enc({'alg': 'none'})}.{enc(claims)}.sig"


def query(url: str) -> dict:
    """The query parameters of a URL as a plain dict (first value of each)."""
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def mock_http(monkeypatch, handler) -> None:
    """Route every httpx.AsyncClient request to `handler` instead of the network."""
    real = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))


def sign_in(monkeypatch, email="jordan.rivera@example.com") -> dict:
    """Run the whole redirect flow with a fake token endpoint; returns the authorize parameters that were used."""
    params = query(signin.start(8788))

    async def token(form):
        assert form["grant_type"] == "authorization_code" and form["code_verifier"] and form["resource"] == signin.RESOURCE
        return {"access_token": "access-1", "refresh_token": "refresh-1", "expires_in": 3600, "scope": signin.SCOPES,
                "id_token": jwt({"iss": signin.ISSUER, "aud": "oaiapp_test", "nonce": params["nonce"], "exp": time.time() + 600,
                                 "sub": "user-1", "email": email, "name": "Jordan"})}
    monkeypatch.setattr(signin, "_token_request", token)
    asyncio.run(signin.finish({"code": "abc", "state": params["state"], "client_id": "oaiapp_test"}))
    return params


def test_first_authorize_url_registers_the_app():
    p = query(signin.start(8788))
    assert p["client_id"] == "dynamic_agent_client" and p["agent_name_hint"] == "JobPortal"
    assert p["ext_agent_host_id"].startswith("urn:uuid:")
    assert p["redirect_uri"] == "http://127.0.0.1:8788/auth/callback"
    assert "chatgpt.tokens.use.direct" in p["scope"].split() and p["resource"] == "https://api.openai.com/v1"
    assert p["code_challenge_method"] == "S256" and p["state"] in signin._pending


def test_sign_in_flow_and_reauthorization(monkeypatch):
    first = sign_in(monkeypatch)
    st = signin.status()
    assert st["signed_in"] and st["email"] == "jordan.rivera@example.com"
    again = query(signin.start(9000))
    assert again["client_id"] == "oaiapp_test" and "agent_name_hint" not in again
    assert again["ext_agent_host_id"] == first["ext_agent_host_id"] and again["login_hint"] == "jordan.rivera@example.com"
    assert "access-1" not in json.dumps(st)  # tokens never leave the server


def test_sign_in_rejects_a_bad_state_or_nonce(monkeypatch):
    with pytest.raises(signin.AuthError, match="expired"):
        asyncio.run(signin.finish({"code": "x", "state": "nope", "client_id": "oaiapp_test"}))
    params = query(signin.start(8788))

    async def token(form):
        return {"access_token": "a", "refresh_token": "r", "scope": signin.SCOPES,
                "id_token": jwt({"iss": signin.ISSUER, "aud": "oaiapp_test", "nonce": "wrong", "exp": time.time() + 600})}
    monkeypatch.setattr(signin, "_token_request", token)
    with pytest.raises(signin.AuthError, match="didn't check out"):
        asyncio.run(signin.finish({"code": "abc", "state": params["state"], "client_id": "oaiapp_test"}))
    assert not signin.status()["signed_in"]


def test_a_stale_sign_in_link_is_refused():
    params = query(signin.start(8788))
    signin._pending[params["state"]]["created"] -= signin.SIGN_IN_TIMEOUT + 1
    with pytest.raises(signin.AuthError, match="expired"):
        asyncio.run(signin.finish({"code": "abc", "state": params["state"], "client_id": "oaiapp_test"}))


def test_refresh_rotates_tokens(monkeypatch):
    sign_in(monkeypatch)
    d = signin._load()
    d["expires_at"] = time.time() - 1
    signin._save(d)

    async def refresh(form):
        assert form["grant_type"] == "refresh_token" and form["refresh_token"] == "refresh-1" and form["client_id"] == "oaiapp_test"
        assert "scope" not in form
        return {"access_token": "access-2", "refresh_token": "refresh-2", "expires_in": 3600}
    monkeypatch.setattr(signin, "_token_request", refresh)
    assert asyncio.run(signin.access_token()) == "access-2"
    assert signin._load()["refresh_token"] == "refresh-2"


@pytest.mark.parametrize("reply, ends_sign_in", [
    ({"error": "invalid_grant", "error_description": "Refresh token expired"}, True),
    ({"error": {"code": "invalid_grant", "message": "Refresh token expired"}}, True),
    ({"error": "temporarily_unavailable"}, False),
])
def test_a_refused_refresh(monkeypatch, reply, ends_sign_in):
    real_token_request = signin._token_request
    sign_in(monkeypatch)
    monkeypatch.setattr(signin, "_token_request", real_token_request)
    d = signin._load()
    d["expires_at"] = time.time() - 1
    signin._save(d)

    def token_endpoint(request: httpx.Request) -> httpx.Response:
        assert str(request.url) == signin.TOKEN_URL
        return httpx.Response(400, json=reply)
    mock_http(monkeypatch, token_endpoint)
    with pytest.raises(signin.AuthError) as raised:
        asyncio.run(signin.access_token())
    assert isinstance(raised.value, signin.NotSignedIn) == ends_sign_in
    assert signin.status()["signed_in"] != ends_sign_in  # only invalid_grant ends the sign-in
    assert signin._load()["client_id"] == "oaiapp_test"  # the registration is kept for the next sign-in


def offline(request: httpx.Request) -> httpx.Response:
    """A mock_http handler for a computer with no connection."""
    raise httpx.ConnectError("offline", request=request)


def test_sign_out_forgets_the_tokens_even_when_offline(monkeypatch):
    sign_in(monkeypatch)
    mock_http(monkeypatch, offline)
    out = asyncio.run(signin.sign_out())
    assert not out["signed_in"] and "Couldn't reach OpenAI" in out["note"]
    assert "refresh_token" not in signin._load()


def test_a_sign_in_without_a_connection_is_a_clear_error(monkeypatch):
    params = query(signin.start(8788))
    mock_http(monkeypatch, offline)
    # An AuthError, not a raw network error: the sign-in page shows its message instead of an Internal Server Error.
    with pytest.raises(signin.AuthError, match="Couldn't reach OpenAI's sign-in server"):
        asyncio.run(signin.finish({"code": "abc", "state": params["state"], "client_id": "oaiapp_test"}))


def test_the_model_list_without_a_connection_is_an_ai_error(monkeypatch):
    async def token():
        return "test-token"

    monkeypatch.setattr(signin, "access_token", token)
    providers.set_provider("chatgpt")
    mock_http(monkeypatch, offline)
    with pytest.raises(ai.AIError, match="Can't reach"):  # the Settings route turns it into a 502, not a 500
        asyncio.run(ai.models(force=True))


def test_not_signed_in_is_a_clear_error():
    with pytest.raises(ai.NotSignedIn, match="Connect an AI"):
        asyncio.run(ai.run("hi", system="s", schema={"type": "object"}, stage="triage", purpose="t"))


# ---------------------------------------------------------------- the Responses loop

def sse(*events) -> bytes:
    """Events as the body of a streamed Responses API reply: an "event:" line and a "data:" line for each."""
    return "".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode()


def done(tokens=50):
    """The event that ends a streamed reply, with its token count."""
    return {"type": "response.completed", "response": {"usage": {"total_tokens": tokens}, "output": []}}


def item(i):
    """The event that hands over one finished output item."""
    return {"type": "response.output_item.done", "item": i}


@pytest.fixture
def openai_mock(monkeypatch):
    """A scripted OpenAI: each /responses call pops the next reply. Records every request body."""
    state = {"replies": [], "bodies": []}

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer test-token"
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "gpt-test", "visibility": "list"}, {"id": "hidden", "visibility": "hide"}]})
        state["bodies"].append(json.loads(request.content))
        reply = state["replies"].pop(0)
        if isinstance(reply, httpx.Response):
            return reply
        return httpx.Response(200, headers={"content-type": "text/event-stream"}, content=sse(*reply))

    mock_http(monkeypatch, handler)

    async def token():
        return "test-token"
    monkeypatch.setattr(signin, "access_token", token)
    providers.set_provider("chatgpt")
    return state


SCHEMA = {"type": "object", "properties": {"score": {"type": "integer"}}, "required": ["score"]}


def call(name, args, call_id="c1"):
    """The event for the model calling one of JobPortal's tools with these arguments."""
    return item({"type": "function_call", "id": "fc_1", "call_id": call_id, "name": name, "arguments": json.dumps(args), "namespace": "jobportal"})


def test_structured_result_through_submit_result(openai_mock):
    openai_mock["replies"] = [[item({"type": "reasoning", "id": "rs_1", "summary": [], "encrypted_content": "enc"}),
                               call("submit_result", {"score": 87}), done(120)]]
    out = asyncio.run(ai.run("score this", system="sys", schema=SCHEMA, stage="triage", purpose="triage"))
    assert out["score"] == 87 and out["_tokens"] == 120
    body = openai_mock["bodies"][0]
    assert body["store"] is False and body["stream"] is True and body["model"] == "gpt-test"
    assert body["tools"][0]["type"] == "namespace" and body["tools"][0]["tools"][0]["name"] == "submit_result"
    assert "reasoning.encrypted_content" in body["include"] and body["reasoning"] == {"effort": "low"}
    assert not any(k in body for k in ("temperature", "max_output_tokens", "previous_response_id"))


def test_usage_for_the_sidebar_card(openai_mock):
    before = ai.usage()
    assert before["requests"] == 0 and before["tokens"] == 0 and before["running"] == 0 and not before["capped"]
    openai_mock["replies"] = [[call("submit_result", {"score": 87}), done(120)]]
    asyncio.run(ai.run("score this", system="sys", schema=SCHEMA, stage="triage", purpose="triage"))
    after = ai.usage()
    assert after["model"] == "gpt-test" and after["model_note"] == "last used"  # nothing runs now, so it's the last one
    assert after["requests"] == 1 and after["tokens"] == 120 and after["slots"] == 3


def test_web_task_fetches_pages_and_falls_back_without_search(openai_mock, monkeypatch):
    async def fake_fetch(url):
        return f"HTTP 200 {url}\n\nJob posting text"
    monkeypatch.setattr(ai, "fetch_public", fake_fetch)
    refused = httpx.Response(400, json={"error": {"message": "web_search is not supported for this account", "code": "invalid_request"}})
    openai_mock["replies"] = [refused, [call("fetch_url", {"url": "https://example.com/job"}), done(30)],
                              [call("submit_result", {"score": 70}, "c2"), done(40)]]
    out = asyncio.run(ai.run("find jobs", system="sys", schema=SCHEMA, stage="hunt", purpose="hunt", web=True))
    assert out["score"] == 70 and out["_tools"]["pages"] == 1 and ai.web_search_ok is False
    first, retry, second = openai_mock["bodies"]
    assert any(t.get("type") == "web_search" for t in first["tools"])
    assert not any(t.get("type") == "web_search" for t in retry["tools"])
    replay = second["input"]
    assert replay[1] == {"type": "function_call", "call_id": "c1", "name": "fetch_url", "arguments": json.dumps({"url": "https://example.com/job"}),
                         "namespace": "jobportal"}  # replayed without its server id
    assert replay[2]["type"] == "function_call_output" and "Job posting text" in replay[2]["output"]


def test_one_turn_reads_a_limited_number_of_pages(openai_mock, monkeypatch):
    fetched = []

    async def fake_fetch(url):
        fetched.append(url)
        return f"HTTP 200 {url}\n\nJob posting text"
    monkeypatch.setattr(ai, "fetch_public", fake_fetch)
    ai.web_search_ok = False
    many = [call("fetch_url", {"url": f"https://example.com/job{i}"}, f"c{i}") for i in range(ai.MAX_FETCHES_PER_TURN + 2)]
    openai_mock["replies"] = [[*many, done(30)], [call("submit_result", {"score": 9}, "cz"), done(10)]]
    out = asyncio.run(ai.run("find jobs", system="sys", schema=SCHEMA, stage="hunt", purpose="hunt", web=True))
    assert out["score"] == 9 and len(fetched) == ai.MAX_FETCHES_PER_TURN and out["_tools"]["pages"] == ai.MAX_FETCHES_PER_TURN
    replies = [i["output"] for i in openai_mock["bodies"][1]["input"] if i["type"] == "function_call_output"]
    assert sum(r.startswith("Skipped") for r in replies) == 2


@pytest.mark.skipif(os.name == "nt", reason="Windows ignores file modes")
def test_saved_tokens_are_never_readable_by_other_users(monkeypatch):
    modes = []
    real_fdopen = os.fdopen

    def watch(fd, *a, **kw):
        modes.append(os.fstat(fd).st_mode & 0o777)  # the mode before anything is written
        return real_fdopen(fd, *a, **kw)
    monkeypatch.setattr(os, "fdopen", watch)
    old_umask = os.umask(0)  # the loosest umask, so only the code itself can make the file private
    try:
        signin._save({"access_token": "secret"})
    finally:
        os.umask(old_umask)
    assert modes == [0o600] and signin.STORE.stat().st_mode & 0o777 == 0o600


def test_a_search_refusal_without_search_is_an_error_not_a_retry(openai_mock):
    openai_mock["replies"] = [httpx.Response(400, json={"error": {"message": "web_search is not supported for this account"}})]
    with pytest.raises(ai.AIError, match="web_search"):
        asyncio.run(ai.run("x", system="s", schema=SCHEMA, stage="triage", purpose="t"))
    assert len(openai_mock["bodies"]) == 1


def test_missing_fields_get_a_second_chance(openai_mock):
    openai_mock["replies"] = [[call("submit_result", {}), done()], [call("submit_result", {"score": 5}, "c2"), done()]]
    assert asyncio.run(ai.run("x", system="s", schema=SCHEMA, stage="triage", purpose="t"))["score"] == 5
    assert "Missing required fields: score" in openai_mock["bodies"][1]["input"][-1]["output"]


def test_submit_result_rejects_values_that_violate_the_schema(openai_mock):
    openai_mock["replies"] = [
        [call("submit_result", {"score": "high"}), done()],
        [call("submit_result", {"score": 5}, "c2"), done()],
    ]
    assert asyncio.run(ai.run("x", system="s", schema=SCHEMA, stage="triage", purpose="t"))["score"] == 5
    correction = openai_mock["bodies"][1]["input"][-1]["output"]
    assert "schema" in correction and "score" in correction


def test_plain_text_json_is_validated_before_acceptance(openai_mock):
    def answer(value):
        return item({"type": "message", "id": "msg", "role": "assistant",
                     "content": [{"type": "output_text", "text": json.dumps(value)}]})

    openai_mock["replies"] = [
        [answer({"score": "high"}), done()],
        [answer({"score": 5}), done()],
    ]
    assert asyncio.run(ai.run("x", system="s", schema=SCHEMA, stage="triage", purpose="t"))["score"] == 5
    assert "schema" in openai_mock["bodies"][1]["input"][-1]["content"][0]["text"]


def test_schema_constraints_are_applied_beyond_required_fields(openai_mock):
    schema = {
        "type": "object",
        "properties": {"score": {"type": "integer", "minimum": 1}},
        "required": ["score"],
    }
    openai_mock["replies"] = [
        [call("submit_result", {"score": 0}), done()],
        [call("submit_result", {"score": 1}, "c2"), done()],
    ]
    assert asyncio.run(ai.run("x", system="s", schema=schema, stage="triage", purpose="t"))["score"] == 1
    assert "schema" in openai_mock["bodies"][1]["input"][-1]["output"]


def test_bad_tool_calls_get_a_reply(openai_mock):
    not_an_object = item({"type": "function_call", "call_id": "c1", "name": "submit_result", "arguments": "[1, 2]"})
    openai_mock["replies"] = [[not_an_object, call("send_email", {}, "c2"), done()], [call("submit_result", {"score": 3}, "c3"), done()]]
    assert asyncio.run(ai.run("x", system="s", schema=SCHEMA, stage="triage", purpose="t"))["score"] == 3
    replies = [i["output"] for i in openai_mock["bodies"][1]["input"] if i["type"] == "function_call_output"]
    assert "valid JSON object" in replies[0] and "no tool called send_email" in replies[1]


def test_a_failed_task_still_logs_its_tokens(openai_mock):
    failed = {"type": "response.failed", "response": {"error": {"code": "server_error", "message": "boom"}}}
    openai_mock["replies"] = [[call("send_email", {}), done(40)], [failed]]
    with pytest.raises(ai.AIError, match="server_error: boom"):
        asyncio.run(ai.run("x", system="s", schema=SCHEMA, stage="triage", purpose="t"))
    assert db.one("SELECT tokens, ok, error FROM ai_calls") == {"tokens": 40, "ok": 0, "error": "server_error: boom"}
    assert bus.state["tokens"] == 40


def test_usage_cap_and_plan_errors(openai_mock):
    openai_mock["replies"] = [[{"type": "response.failed", "response": {"error": {"code": "subscription_sharing_usage_limit_exceeded",
                                                                                   "message": "cap"}}}]]
    with pytest.raises(ai.UsageLimitError):
        asyncio.run(ai.run("x", system="s", schema=SCHEMA, stage="triage", purpose="t"))
    assert ai.usage_high()
    openai_mock["replies"] = [httpx.Response(403, json={"error": {"code": "subscription_sharing_user_not_eligible", "message": "no"}})]
    with pytest.raises(ai.AIError, match="Go, Plus or Pro"):
        asyncio.run(ai.run("x", system="s", schema=SCHEMA, stage="triage", purpose="t"))


def test_models_are_listed_for_the_account(openai_mock):
    assert asyncio.run(ai.models()) == ["gpt-test"]


def test_fetch_refuses_local_private_and_malformed_addresses():
    urls = ("http://127.0.0.1:8788/api/settings", "http://localhost/", "http://192.168.1.10/", "http://[::1]/", "file:///etc/passwd",
            "http://[::1", "http://example.com:99999/", f"http://{'a' * 64}.com/")
    for url in urls:
        text = asyncio.run(webfetch.fetch_public(url))  # always a reply for the model, never an exception
        assert any(s in text for s in ("can't be fetched", "Only public", "isn't a valid URL")), url


def test_fetch_connects_to_the_address_it_checked(monkeypatch):
    """The name is looked up once. The request goes to that address, with the real name as Host and for TLS, so a DNS
    server can't swap in a private address between the check and the connection."""
    lookups, seen = [], {}

    def getaddrinfo(host, port):
        lookups.append(host)
        return [(None, None, None, "", ("93.184.215.14", 0))]
    monkeypatch.setattr(webfetch.socket, "getaddrinfo", getaddrinfo)

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(url=str(request.url), host=request.headers["host"], sni=request.extensions.get("sni_hostname"))
        return httpx.Response(200, headers={"content-type": "text/html"}, content=b"<p>Software Engineering Intern</p>")
    real = httpx.AsyncClient
    monkeypatch.setattr(webfetch.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    text = asyncio.run(webfetch.fetch_public("https://jobs.example.com/apply?id=7"))
    assert "Software Engineering Intern" in text and lookups == ["jobs.example.com"]
    assert seen == {"url": "https://93.184.215.14/apply?id=7", "host": "jobs.example.com", "sni": "jobs.example.com"}

@pytest.mark.parametrize("container, identifier", [
    ("data", "id"),
    ("models", "slug"),
])
def test_model_response_formats(monkeypatch, container, identifier):
    async def token():
        return "test-token"

    monkeypatch.setattr(signin, "access_token", token)
    providers.set_provider("chatgpt")

    def handler(request):
        assert request.url.path.endswith("/models")
        return httpx.Response(200, json={
            container: [
                {identifier: "model-first", "visibility": "list"},
                {identifier: "model-hidden", "visibility": "hide"},
                {identifier: "model-second"},
                {},
                None,
            ]
        })

    mock_http(monkeypatch, handler)
    assert asyncio.run(ai.models(force=True)) == [
        "model-first",
        "model-second",
    ]
