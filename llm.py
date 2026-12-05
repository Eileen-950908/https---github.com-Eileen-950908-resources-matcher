"""AI 呼叫的唯一入口（OpenAI 相容格式）：可接 Google Gemini（免費額度）、OpenAI，或任何相容的服務。
安全與額度保護：
1. API 金鑰絕不寫在程式碼裡、不存檔；只放記憶體，而且用「執行緒區域變數」保存，不同使用者互不影響。
2. 站長的共用金鑰有三道保護：每位訪客次數上限、全站每分鐘上限、全站每日上限；用完會退回內建結果。
3. 相同的問題直接用快取回答，不重複消耗免費額度。
4. 任何顯示出來的錯誤訊息，都會先把看起來像金鑰的字串遮掉。"""
import hashlib
import json
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict, deque
from datetime import date

PROVIDERS = {
    "gemini": {"label": "Google Gemini", "base": "https://generativelanguage.googleapis.com/v1beta/openai", "model": "gemini-3.5-flash-lite"},
    "openai": {"label": "OpenAI", "base": "https://api.openai.com/v1", "model": "gpt-4o-mini"},
    "custom": {"label": "Custom", "base": "", "model": ""},
}
REASONING_PREFIXES = ("gpt-5", "o1", "o3", "o4")          # 這些模型通常不接受自訂 temperature
LIMITS = {"daily": 500, "per_minute": 8, "cache_max": 300, "cache_ttl": 86400, "retry_wait": 3}
_ctx = threading.local()
_lock = threading.Lock()
_cache = OrderedDict()
_recent = deque()
_daily = {"day": None, "n": 0}
# 全站累計用量（只記次數、秒數、token 數；不記任何問題或回答內容，也不記金鑰）
STATS = {"calls": 0, "cache_hits": 0, "errors": 0, "api_calls": 0, "seconds": 0.0, "prompt_tokens": 0, "completion_tokens": 0}


def _stat(**kw):
    with _lock:
        for k, v in kw.items():
            STATS[k] += v


class _Last:
    """最近一次呼叫的錯誤與秒數；存在執行緒區域變數裡，不同使用者互不影響。"""
    def _d(self):
        if not hasattr(_ctx, "last"):
            _ctx.last = {"error": None, "seconds": 0.0, "cached": False}
        return _ctx.last

    def get(self, k, default=None):
        return self._d().get(k, default)

    def __getitem__(self, k):
        return self._d()[k]

    def __setitem__(self, k, v):
        self._d()[k] = v


LAST = _Last()


def configure_limits(daily=None, per_minute=None):
    if daily is not None:
        LIMITS["daily"] = int(daily)
    if per_minute is not None:
        LIMITS["per_minute"] = int(per_minute)


def use_key(key, shared=False, budget=None, provider="openai", base=None):
    """每次執行頁面時由介面呼叫：設定「這位使用者」要用的金鑰與服務。shared=True 代表這是站長提供的共用金鑰。"""
    _ctx.key = (key or "").strip()
    _ctx.shared = bool(shared and _ctx.key)
    _ctx.budget = budget
    _ctx.provider = provider if provider in PROVIDERS else "custom"
    _ctx.base = (base or PROVIDERS[_ctx.provider]["base"]).rstrip("/")


def _base():
    return getattr(_ctx, "base", PROVIDERS["openai"]["base"])


def redact(s):
    return re.sub(r"(sk-[A-Za-z0-9_\-]{6,}|AIza[A-Za-z0-9_\-]{10,}|AQ\.[A-Za-z0-9_\-]{20,})", "***", str(s))


def _api_message(e):
    try:
        data = json.loads(e.read())
        err = data.get("error", data) if isinstance(data, dict) else data[0].get("error", {})
        if isinstance(err, list):
            err = err[0].get("error", {})
        msg = err.get("message", "")
        code = err.get("code") or err.get("status") or err.get("type") or ""
        return f"{msg} [{code}]" if code else msg
    except Exception:
        return ""


def _request(path, body=None, method="POST", timeout=120):
    req = urllib.request.Request(
        _base() + path, method=method, data=json.dumps(body).encode("utf-8") if body is not None else None,
        headers={"Authorization": f"Bearer {getattr(_ctx, 'key', '')}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def _fail(message, t0):
    STATS["errors"] += 1
    LAST["error"] = redact(message)
    LAST["seconds"] = time.time() - t0
    LAST["cached"] = False


def _reserve_shared():
    """共用金鑰：檢查並登記這次呼叫。回傳錯誤訊息，沒有問題回傳 None。"""
    b = getattr(_ctx, "budget", None)
    now, today = time.time(), date.today().isoformat()
    with _lock:
        if b is not None and b["used"] >= b["max"]:
            return f"共用額度：你這次使用已達上限（{b['max']} 次）"
        if _daily["day"] != today:
            _daily["day"], _daily["n"] = today, 0
        if _daily["n"] >= LIMITS["daily"]:
            return "共用額度：今天的免費 AI 額度已用完"
        while _recent and now - _recent[0] > 60:
            _recent.popleft()
        if len(_recent) >= LIMITS["per_minute"]:
            return "共用額度：目前使用的人比較多，請一分鐘後再試"
        _recent.append(now)
        _daily["n"] += 1
        if b is not None:
            b["used"] += 1
    return None


def _cache_key(model, messages, json_mode, temperature):
    raw = json.dumps([_base(), model, messages, json_mode, temperature], ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def chat(messages, model=None, json_mode=False, timeout=120, temperature=0.2, num_ctx=None):
    """回傳回答文字；失敗回傳 None，原因寫在 LAST['error']。num_ctx 只是為了相容舊程式，這裡不使用。"""
    t0, LAST["error"], LAST["cached"] = time.time(), None, False
    _stat(calls=1)
    provider = getattr(_ctx, "provider", "openai")
    model = model or PROVIDERS.get(provider, PROVIDERS["openai"])["model"]
    if not getattr(_ctx, "key", ""):
        _fail("沒有 API 金鑰", t0)
        return None
    ck = _cache_key(model, messages, json_mode, temperature)
    with _lock:
        hit = _cache.get(ck)
        if hit and time.time() - hit[0] < LIMITS["cache_ttl"]:
            _cache.move_to_end(ck)
            LAST["seconds"], LAST["cached"] = 0.0, True
            STATS["cache_hits"] += 1
            return hit[1]
    if getattr(_ctx, "shared", False):
        err = _reserve_shared()
        if err:
            _fail(err, t0)
            return None
    body = {"model": model, "messages": messages}
    if temperature is not None and not model.startswith(REASONING_PREFIXES):
        body["temperature"] = temperature
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    if provider == "gemini":
        body["reasoning_effort"] = "low"          # Gemini 2.5 預設會「思考」，用 low 比較快、也省額度
    retried_429 = False
    for _ in range(5):                            # 有些模型不接受某些參數：移除後重試；遇到速率限制等一下再試一次
        try:
            data = _request("/chat/completions", body, timeout=timeout)
            text = (data["choices"][0]["message"].get("content") or "").strip()
            LAST["seconds"] = time.time() - t0
            u = data.get("usage") or {}
            _stat(api_calls=1, seconds=LAST["seconds"], prompt_tokens=int(u.get("prompt_tokens") or 0), completion_tokens=int(u.get("completion_tokens") or 0))
            if not text:
                LAST["error"] = "模型回傳了空白內容（推理模型可能把額度都花在思考上）"
                return None
            with _lock:
                _cache[ck] = (time.time(), text)
                while len(_cache) > LIMITS["cache_max"]:
                    _cache.popitem(last=False)
            return text
        except urllib.error.HTTPError as e:
            msg = _api_message(e)
            low = msg.lower()
            if e.code == 400:
                dropped = False
                for p in ("temperature", "response_format", "reasoning_effort"):
                    if p in low and p in body:
                        body.pop(p)
                        dropped = True
                if dropped:
                    continue
            if e.code == 429 and not retried_429:
                retried_429 = True
                time.sleep(LIMITS["retry_wait"])
                continue
            _fail(f"HTTP {e.code}：{msg}" if msg else f"HTTP {e.code}", t0)
            return None
        except (TimeoutError, socket.timeout):
            _fail(f"等了 {timeout} 秒還沒有回應", t0)
            return None
        except urllib.error.URLError as e:
            r = str(e.reason)
            _fail(f"等了 {timeout} 秒還沒有回應" if "timed out" in r else f"連不到 AI 服務（{r}），請檢查網路", t0)
            return None
        except Exception as e:  # noqa: BLE001
            _fail(f"{type(e).__name__}：{e}", t0)
            return None
    _fail("請求被模型拒絕（參數不相容）", t0)
    return None


def list_models(timeout=30):
    """回傳 (模型清單, 錯誤)。只保留能聊天的文字模型。"""
    if not getattr(_ctx, "key", ""):
        return [], "沒有 API 金鑰"
    try:
        ids = [m["id"].replace("models/", "") for m in _request("/models", method="GET", timeout=timeout).get("data", [])]
    except urllib.error.HTTPError as e:
        return [], redact(f"HTTP {e.code}：{_api_message(e)}")
    except Exception as e:  # noqa: BLE001
        return [], redact(f"{type(e).__name__}：{e}")
    bad = ("embedding", "whisper", "tts", "dall", "audio", "realtime", "image", "transcribe", "moderation", "search", "instruct",
           "codex", "computer", "preview", "aqa", "imagen", "veo", "live", "robotics")
    keep = sorted({i for i in ids if (i.startswith(("gpt", "gemini")) or re.match(r"o\d", i)) and not any(b in i for b in bad)})
    return keep, None


def hint(error, lang="zh"):
    """把錯誤原因翻成下一步該做什麼。"""
    e = (error or "")
    low, zh = e.lower(), lang == "zh"
    if "沒有 api 金鑰" in low:
        return ("目前沒有可用的 AI 金鑰。請在左側「使用我自己的金鑰」貼上，或請站長設定免費金鑰。" if zh else "No AI key is available. Paste your own in the sidebar, or ask the site owner to set up a free key.")
    if "共用額度" in e:
        return ("網站提供的免費 AI 額度暫時用完，已改用內建結果。可以稍後再試，或在左側貼上你自己的金鑰就沒有這個限制。" if zh else "The site's free AI quota is used up for now, so built-in results are shown. Try again later, or paste your own key in the sidebar to remove the limit.")
    if "http 401" in low or "http 403" in low or "incorrect api key" in low or "invalid_api_key" in low or "api key not valid" in low or "permission_denied" in low:
        return ("API 金鑰無效、被撤銷或沒有權限。請確認複製完整，或重新建立。" if zh else "The API key is invalid, revoked or lacks permission. Check that you copied all of it, or create a new one.")
    if "insufficient_quota" in low or "http 429" in low or "quota" in low or "resource_exhausted" in low:
        return ("額度或速率用完了（免費額度每分鐘與每天都有上限）。請稍後再試；若是 OpenAI，也可能是帳戶沒有餘額，要到 API 後台 Billing 儲值（ChatGPT 訂閱不含 API 額度）。" if zh else "Quota or rate limit reached (free tiers have per-minute and per-day caps). Try again later; with OpenAI it may also mean no credit left; add credit under Billing on the API platform (a ChatGPT subscription does not include API credit).")
    if "http 404" in low or "does not exist" in low or "model_not_found" in low or "not found" in low or "do not have access" in low:
        return ("找不到這個模型，或你的帳號沒有權限。按「載入可用模型」從清單挑一個。" if zh else "The model was not found or your account has no access. Press “Load available models” and pick one.")
    if "還沒有回應" in e or "timed out" in low:
        return ("等太久了。換一個較小或較快的模型，再試一次。" if zh else "It took too long. Try a smaller or faster model.")
    if "連不到" in e:
        return ("連不到 AI 服務。請檢查網路連線或代理設定。" if zh else "Cannot reach the AI service. Check your network connection or proxy settings.")
    return ""


def ping(model=None, timeout=60):
    """回傳 (成功與否, 秒數, 訊息)。"""
    text = chat([{"role": "user", "content": "Reply with the single word OK."}], model=model, timeout=timeout, temperature=0)
    return text is not None, LAST["seconds"], (text if text is not None else LAST["error"])
