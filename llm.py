"""與本機 Ollama 溝通的唯一入口。
重點：(1) 不經過系統代理，避免 localhost 被代理擋住；(2) 等待時間 300 秒，第一次載入模型很慢；
(3) 請 Ollama 把模型留在記憶體 30 分鐘，之後的回應會快很多；(4) 失敗時記下真正的原因，畫面才能告訴你哪裡出錯。"""
import json
import socket
import time
import urllib.error
import urllib.request

URL = "http://127.0.0.1:11434/api/chat"
LAST = {"error": None, "seconds": 0.0}
_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def chat(messages, model="qwen2.5:7b", json_mode=False, timeout=300, temperature=0.2, num_ctx=None):
    """回傳回答文字；失敗回傳 None，原因寫在 LAST['error']。"""
    body = {"model": model, "stream": False, "messages": messages, "keep_alive": "30m", "options": {"temperature": temperature}}
    if num_ctx:
        body["options"]["num_ctx"] = num_ctx
    if json_mode:
        body["format"] = "json"
    req = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    t0, LAST["error"] = time.time(), None
    try:
        with _opener.open(req, timeout=timeout) as resp:
            text = json.loads(resp.read())["message"]["content"].strip()
        LAST["seconds"] = time.time() - t0
        if not text:
            LAST["error"] = "模型回傳了空白內容"
        return text or None
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = json.loads(e.read()).get("error", "")
        except Exception:
            pass
        LAST["error"] = f"HTTP {e.code}：{detail}" if detail else f"HTTP {e.code}"
    except (TimeoutError, socket.timeout):
        LAST["error"] = f"等了 {timeout} 秒還沒有回應（模型可能還在載入，或電腦跑這個模型太慢）"
    except urllib.error.URLError as e:
        r = str(e.reason)
        LAST["error"] = (f"等了 {timeout} 秒還沒有回應（模型可能還在載入，或電腦跑這個模型太慢）" if "timed out" in r
                         else f"連不到 Ollama（{r}）。請確認 Ollama 已啟動")
    except Exception as e:  # noqa: BLE001
        LAST["error"] = f"{type(e).__name__}：{e}"
    LAST["seconds"] = time.time() - t0
    return None


def hint(error, lang="zh"):
    """把錯誤原因翻成下一步該做什麼。"""
    e = error or ""
    zh = lang == "zh"
    if "not found" in e or "HTTP 404" in e:
        return ("找不到這個模型。請在終端機輸入 ollama list，把畫面左側的模型名稱改成清單裡的名稱，或重新輸入 ollama pull 模型名稱。" if zh
                else "The model was not found. Run `ollama list` and use exactly that name in the sidebar, or run `ollama pull <name>` again.")
    if "連不到" in e or "refused" in e or "Connection" in e:
        return ("Ollama 沒有在執行。請從開始選單打開 Ollama（工作列要有圖示），再試一次。" if zh
                else "Ollama is not running. Open Ollama from the Start menu (its icon should be in the taskbar) and try again.")
    if "還沒有回應" in e or "timed out" in e:
        return ("模型太慢。先在終端機輸入 ollama run 模型名稱 讓它載入，等它回覆後再回來；或改用較小的模型，例如 qwen2.5:3b。" if zh
                else "The model is too slow. Load it first with `ollama run <name>` and wait for a reply, or switch to a smaller model such as qwen2.5:3b.")
    return ""


def ping(model="qwen2.5:7b", timeout=300):
    """回傳 (成功與否, 秒數, 訊息)。"""
    text = chat([{"role": "user", "content": "Reply with the single word OK."}], model=model, timeout=timeout, temperature=0)
    return text is not None, LAST["seconds"], (text if text is not None else LAST["error"])
