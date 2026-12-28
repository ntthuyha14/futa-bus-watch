"""Kiem tra futabus.vn da mo ban ve chua, co thi bao Windows toast + am thanh.

Chay 1 lan roi thoat (Task Scheduler goi lai moi 15 phut).
  python futa_watch.py          # kiem tra binh thuong
  python futa_watch.py --test   # chi ban thu thong bao
"""
import json
import os
import subprocess
import sys
import time
import webbrowser
from datetime import datetime
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "config.json"
LOCAL = HERE / "local.json"  # cau hinh rieng tu (ntfy_topic), khong dua len git
STATE = Path(os.environ.get("FUTA_STATE") or HERE / "state.json")
LOG = HERE / "futa_watch.log"
IS_WIN = sys.platform == "win32"
WAIT_SECONDS = 30  # cho trang goi API sau khi load


def log(msg: str) -> None:
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {msg}"
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    try:
        print(line)
    except Exception:
        pass


def notify(title: str, body: str) -> None:
    """Windows toast qua PowerShell (khong can cai them gi) + tieng beep."""
    if not IS_WIN:
        return
    def esc(s: str) -> str:
        return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                 .replace("'", "''"))
    ps = f"""
[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null
[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml('<toast scenario="reminder"><visual><binding template="ToastGeneric"><text>{esc(title)}</text><text>{esc(body)}</text></binding></visual><audio src="ms-winsoundevent:Notification.Looping.Alarm" loop="false"/><actions><action content="OK" arguments="ok" activationType="system"/></actions></toast>')
$app = '{{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}}\\WindowsPowerShell\\v1.0\\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($app).Show([Windows.UI.Notifications.ToastNotification]::new($xml))
"""
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        creationflags=0x08000000,  # CREATE_NO_WINDOW
    )
    try:
        import winsound
        for _ in range(3):
            winsound.Beep(1200, 300)
            time.sleep(0.15)
    except Exception:
        pass


def notify_ntfy(topic: str, title: str, body: str, click_url: str = "") -> None:
    """Day thong bao len dien thoai qua app ntfy (ntfy.sh)."""
    if not topic:
        return
    import urllib.request
    import urllib.parse
    req = urllib.request.Request(
        "https://ntfy.sh/",
        data=json.dumps({
            "topic": topic, "title": title, "message": body,
            "priority": 5, "tags": ["bus", "rotating_light"],
            **({"click": click_url, "actions": [
                {"action": "view", "label": "Đặt vé", "url": click_url}]} if click_url else {}),
        }).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(req, timeout=20).read()
    except Exception as e:
        log(f"ntfy LOI: {e!r}")


def check(page, url: str):
    """Tra ve (status, trips). status: 'open' | 'not_open' | 'error'."""
    results = []

    def on_response(resp):
        u = resp.url.split("?")[0]
        if u.endswith("/vato/v1/search/trip-by-route") and resp.request.method == "POST":
            try:
                results.append(resp.json())
            except Exception:
                pass

    page.on("response", on_response)
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        deadline = time.time() + WAIT_SECONDS
        while time.time() < deadline and not results:
            page.wait_for_timeout(500)
    finally:
        page.remove_listener("response", on_response)

    if not results:
        return "not_open", []
    data = results[-1].get("data") or results[-1]
    items = (data or {}).get("items") or []
    trips = []
    for it in items:
        trips.append({
            "id": it.get("tripId"),
            "time": it.get("rawDepartureTime") or it.get("departureTime"),
            "date": it.get("rawDepartureDate"),
            "seat_type": it.get("seatTypeName"),
            "price": it.get("price"),
            "empty": it.get("emptySeatQuantity") or 0,
            "route": (lambda r: (f"{r['originHubName']} - {r['destHubName']}"
                                 if r.get("originHubName") and r.get("destHubName")
                                 else r.get("name") or ""))(it.get("route") or {}),
        })
    return "open", trips


def main() -> None:
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    if LOCAL.exists():
        cfg.update(json.loads(LOCAL.read_text(encoding="utf-8")))
    topic = os.environ.get("NTFY_TOPIC") or cfg.get("ntfy_topic", "")

    if "--test" in sys.argv:
        notify("FUTA: TEST thông báo", "Nếu bạn thấy cái này là thông báo hoạt động.")
        notify_ntfy(topic, "FUTA: TEST thông báo", "Điện thoại đã nhận được thông báo từ tool.")
        return

    min_seats = int(cfg.get("min_empty_seats", 1))
    repeat = max(0, int(cfg.get("repeat_notify", 0)))  # so lan bao khi chuyen van con; 0 = moi luot deu bao
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(locale="vi-VN", user_agent=(
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"))
        page = ctx.new_page()
        for w in cfg["watches"]:
            name, url = w["name"], w["url"]
            try:
                status, trips = check(page, url)
                if status == "not_open":  # trang thinh thoang load cham -> thu lai 1 lan
                    status, trips = check(page, url)
            except Exception as e:
                log(f"[{name}] LOI: {e!r}")
                continue
            ok = [t for t in trips if t["empty"] >= min_seats]
            if status == "not_open":
                log(f"[{name}] chua mo ban (trang khong tim chuyen)")
            else:
                log(f"[{name}] tim thay {len(trips)} chuyen, {len(ok)} chuyen con >= {min_seats} ghe")

            # state[name] = {"sig": [trip ids], "count": so lan da bao cho bo chuyen nay}
            sig = sorted(t["id"] for t in ok)
            prev = state.get(name) or {}
            if isinstance(prev, list):  # dinh dang cu
                prev = {"sig": prev, "count": 1 if prev else 0}
            count = prev.get("count", 0) if sig == prev.get("sig") else 0
            if ok and (repeat == 0 or count < repeat):
                count += 1
                ok.sort(key=lambda t: str(t["time"]))
                lines = [f"{t['time']}" + (f" ({t['route']})" if t["route"] else "")
                         + f" {t['seat_type'] or ''} {t['empty']} ghế"
                         + (f" {int(t['price']):,}đ" if t["price"] else "") for t in ok[:4]]
                more = f" (+{len(ok) - 4} chuyến)" if len(ok) > 4 else ""
                tag = (f" (nhắc lần {count}" + (f"/{repeat}" if repeat else "") + ")") if count > 1 else ""
                title = f"FUTA CÓ VÉ{tag}: {name}"
                notify_ntfy(topic, title, "\n".join(lines) + more, url)
                notify(title, "\n".join(lines) + more)
                log(f"[{name}] DA THONG BAO lan {count}: " + " | ".join(lines))
                if count == 1 and IS_WIN and cfg.get("open_browser_on_found", True):
                    webbrowser.open(url)
            state[name] = {"sig": sig, "count": count if ok else 0}
        browser.close()

    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
