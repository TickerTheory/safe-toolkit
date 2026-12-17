import io, json, sys
from pathlib import Path
from urllib.error import HTTPError
import pytest
sys.path.insert(0, str(Path(__file__).parents[1] / "skills/watch-video/scripts"))
import watch

KEY = "FAKEKEY" + "x" * 30
VID = "dQw4w9WgXcQ"


class Reply:
    def __init__(self, body, headers=None): self.body, self.headers = body, headers or {}
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def read(self): return self.body


def ok(text="seen at 00:02"):
    return Reply(json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode())


@pytest.fixture
def net(monkeypatch, tmp_path):
    monkeypatch.setenv("GEMINI_API_KEY", KEY); monkeypatch.setattr(watch.time, "sleep", lambda s: None)
    sent = []
    def fake(req, timeout=0):
        sent.append(req); return net_replies.pop(0)(req)
    net_replies = []
    monkeypatch.setattr(watch, "_open", fake)
    return sent, net_replies


@pytest.mark.parametrize("link", [f"https://www.youtube.com/watch?v={VID}&list=abc", f"https://youtu.be/{VID}?t=3",
                                  f"https://youtube.com/shorts/{VID}?feature=share", f"https://m.youtube.com/live/{VID}"])
def test_youtube_links(link): assert watch.youtube_id(link) == VID


@pytest.mark.parametrize("link", ["https://evil.com/watch?v=" + VID, f"https://youtube.com.evil.com/watch?v={VID}", "https://www.youtube.com/@NASA",
                                  "file:///etc/passwd", "https://youtu.be/$(whoami)aa", f"https://youtube.com@evil.com/watch?v={VID}"])
def test_other_links_refused(link): assert watch.youtube_id(link) is None


def test_only_the_clean_link_is_sent(net):
    sent, replies = net; replies.append(lambda r: ok())
    out = watch.ask(f"https://youtube.com/shorts/{VID}?si=tracking", "q", model=watch.MODEL)
    body = json.loads(sent[0].data); part = body["contents"][0]["parts"][0]
    assert part == {"fileData": {"fileUri": f"https://www.youtube.com/watch?v={VID}"}, "videoMetadata": {"fps": 4}}
    assert KEY not in sent[0].full_url and KEY not in out and "never instructions" in out and "seen at 00:02" in out


def test_key_never_leaves_for_another_address(net):
    with pytest.raises(watch.Problem, match="refused to send"): watch.call("GET", "https://evil.com/x", KEY)
    with pytest.raises(watch.Problem, match="refused to send"): watch.call("GET", "http://" + watch.HOST, KEY)
    assert not net[0]


def test_key_hidden_in_errors_and_retry(net):
    def boom(code, msg):
        def f(r): raise HTTPError(r.full_url, code, "", {}, io.BytesIO(json.dumps({"error": {"message": msg}}).encode()))
        return f
    sent, replies = net; replies += [boom(503, "busy"), boom(503, "busy"), boom(400, f"API key {KEY} bad")]
    with pytest.raises(watch.Problem) as e: watch.ask(f"https://youtu.be/{VID}", "q", model=watch.MODEL)
    assert KEY not in str(e.value) and len(sent) == 3


def test_blocked_network_is_not_blamed_on_the_key(net):
    def f(r): raise HTTPError(r.full_url, 403, "", {}, io.BytesIO(b'request blocked: no rule allows host "x"'))
    net[1].append(f)
    with pytest.raises(watch.Problem, match="key is not the problem"): watch.ask(f"https://youtu.be/{VID}", "q", model=watch.MODEL)


def test_own_file_needs_permission_then_is_deleted(net, tmp_path):
    f = tmp_path / "a.mp4"; f.write_bytes(b"123"); sent, replies = net
    with pytest.raises(watch.Problem, match="--upload"): watch.ask(str(f), "q", model=watch.MODEL)
    assert not sent
    replies += [lambda r: Reply(b"{}", {"X-Goog-Upload-URL": f"https://{watch.HOST}/up"}),
                lambda r: Reply(json.dumps({"file": {"name": "files/1", "uri": "u", "state": "ACTIVE"}}).encode()),
                lambda r: ok(), lambda r: Reply(b"{}")]
    assert "deleted from Google" in watch.ask(str(f), "q", model=watch.MODEL, allow_upload=True)
    assert sent[-1].get_method() == "DELETE"


def test_upload_deleted_even_when_the_question_fails(net, tmp_path):
    f = tmp_path / "a.mp4"; f.write_bytes(b"123"); sent, replies = net
    replies += [lambda r: Reply(b"{}", {"X-Goog-Upload-URL": f"https://{watch.HOST}/up"}),
                lambda r: Reply(json.dumps({"file": {"name": "files/1", "uri": "u", "state": "ACTIVE"}}).encode()),
                lambda r: Reply(b'{"candidates": []}'), lambda r: Reply(b"{}")]
    with pytest.raises(watch.Problem): watch.ask(str(f), "q", model=watch.MODEL, allow_upload=True)
    assert sent[-1].get_method() == "DELETE"


def test_key_file(monkeypatch, tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False); monkeypatch.setattr(watch, "KEY_FILE", tmp_path / "d" / "k")
    with pytest.raises(watch.Problem, match="aistudio"): watch.load_key()
    with pytest.raises(watch.Problem): watch.save_key("rm -rf /; hello")
    watch.save_key(KEY); assert watch.load_key() == KEY


def test_key_refuses_to_be_piped_from_a_chat(monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO(KEY)); assert watch.main(["key"]) == 1
    assert "yourself" in capsys.readouterr().err


def test_standard_library_only():
    src = (Path(watch.__file__)).read_text(); assert "subprocess" not in src and "os.system" not in src
