"""Gemini REST 클라이언트 (표준 라이브러리만). 키는 헤더로만 보내고 로그·응답에는 남기지 않는다.

모델: .env 의 GEMINI_MODEL, 없으면 models.list 에서 고른 Flash 계열.
시험 모드: DATUM_LLM_FIXTURES=<폴더> 이면 네트워크 대신 <폴더>/<task>.json 을 응답으로 쓴다 (키 없이 파이프라인 시험용).
"""
import json, os, re, threading, time, urllib.error, urllib.request
from pathlib import Path

API = "https://generativelanguage.googleapis.com/v1beta"
PREFER = ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-3-flash-preview", "gemini-2.5-flash"]
_model_cache = {}


class LLMError(RuntimeError):
    pass


def key():
    return os.environ.get("GEMINI_API_KEY", "").strip()


def redact(text):
    k = key()
    return text.replace(k, "***") if k else text


def _req(method, path, body=None, timeout=180):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{API}/{path}", data=data, method=method,
                                 headers={"x-goog-api-key": key(), "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        msg = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(msg)["error"]["message"]
        except Exception:
            pass
        raise LLMError(redact(f"Gemini HTTP {e.code}: {msg[:300]}")) from None
    except urllib.error.URLError as e:
        raise LLMError(f"Gemini 연결 실패: {e.reason}") from None


def model():
    if os.environ.get("DATUM_LLM_FIXTURES"):
        return "fixtures"
    want = os.environ.get("GEMINI_MODEL", "").strip()
    if want:
        return want
    if "auto" in _model_cache:
        return _model_cache["auto"]
    try:
        names = [m["name"].split("/")[-1] for m in _req("GET", "models?pageSize=200", timeout=20).get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
    except LLMError:
        names = []
    pick = next((p for p in PREFER if p in names), None) or next((n for n in names if "flash" in n), None) or PREFER[0]
    _model_cache["auto"] = pick
    return pick


_status_cache = {"val": None, "at": 0.0, "busy": False}
STATUS_TTL_OK, STATUS_TTL_FAIL = 60, 10  # 화면이 3초마다 /api/status 를 부르므로 Gemini 확인은 캐시한다


def _probe():
    try:
        _req("GET", "models?pageSize=1", timeout=15)
        return {"hasKey": True, "model": model(), "ok": True, "message": "연결됨"}
    except LLMError as e:
        return {"hasKey": True, "model": None, "ok": False, "message": str(e)}
    except Exception as e:  # 읽기 타임아웃 등 — 상태 조회가 예외로 끊기면 화면이 데모로 떨어진다
        return {"hasKey": True, "model": None, "ok": False, "message": f"Gemini 확인 실패: {type(e).__name__}"}


def _refresh():
    try:
        _status_cache.update(val=_probe(), at=time.time())
    finally:
        _status_cache["busy"] = False


def status():
    """Gemini 확인은 캐시한다. 만료되면 지난 값을 바로 돌려주고 뒤에서 새로 확인한다(상태 조회가 Gemini 를 기다리지 않게)."""
    if os.environ.get("DATUM_LLM_FIXTURES"):
        return {"hasKey": True, "model": "fixtures", "ok": True, "message": "시험 모드(fixtures)"}
    if not key():
        return {"hasKey": False, "model": None, "ok": False, "message": ".env 에 GEMINI_API_KEY 가 없습니다"}
    c = _status_cache
    if c["val"] is None:  # 서버를 켤 때 한 번 데워 둔다(main 이 부른다)
        c.update(val=_probe(), at=time.time())
    elif time.time() - c["at"] > (STATUS_TTL_OK if c["val"]["ok"] else STATUS_TTL_FAIL) and not c["busy"]:
        c["busy"] = True
        threading.Thread(target=_refresh, daemon=True).start()
    return c["val"]


def _extract_json(text):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
    if start > 0:
        text = text[start:]
    return json.loads(text)


def generate(task, system, user, want_json=True, temperature=0.2, retries=2):
    """task 는 로그·fixtures 용 이름. want_json 이면 dict/list, 아니면 문자열을 돌려준다."""
    fx = os.environ.get("DATUM_LLM_FIXTURES")
    if fx:
        p = Path(fx) / f"{task}.json"
        if not p.is_file():
            raise LLMError(f"fixture 없음: {p.name}")
        raw = p.read_text(encoding="utf-8")
        return json.loads(raw) if want_json else json.loads(raw).get("text", raw)
    if not key():
        raise LLMError(".env 에 GEMINI_API_KEY 가 없습니다")
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": temperature, **({"responseMimeType": "application/json"} if want_json else {})}}
    last = None
    for i in range(retries + 1):
        try:
            res = _req("POST", f"models/{model()}:generateContent", body)
            cand = (res.get("candidates") or [{}])[0]
            text = "".join(p.get("text", "") for p in cand.get("content", {}).get("parts", []))
            if not text:
                raise LLMError(f"빈 응답 (finishReason={cand.get('finishReason')})")
            return _extract_json(text) if want_json else text
        except (LLMError, ValueError) as e:
            last = e
            if "HTTP 4" in str(e) and "HTTP 429" not in str(e):
                break
            time.sleep(2 * (i + 1))
    raise LLMError(f"{task}: {last}")
