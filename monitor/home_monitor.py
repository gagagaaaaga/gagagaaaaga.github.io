#!/usr/bin/python3
r"""
Home Network Doctor: a small monitor that runs on a computer at home.

Every 30 seconds it checks, in order, each link in the chain between this
computer and the internet, plus any devices you list:

    this computer -> Wi-Fi / cable -> router -> modem / provider -> DNS -> websites
                                     \-> your devices (mesh points, printer, cameras, TV...)

It turns the results into a plain-language diagnosis ("Router isn't responding",
"Everything looks good") and serves it on a web page at http://localhost:8765.
With --phones, any phone or laptop on the same Wi-Fi can open it too, at
http://<this-computer's-IP>:8765

Only the Python standard library is used, so there's nothing to install.

    python3 home_monitor.py                 # start the monitor and web page
    python3 home_monitor.py --phones        # let phones on your Wi-Fi open it too
    python3 home_monitor.py --once          # run one check and print a report
    python3 home_monitor.py --simulate router-down   # demo a problem safely

Optional: put a netdoctor.json next to this file to name your devices:
    {"devices": [{"name": "Upstairs mesh", "ip": "192.168.1.3", "type": "mesh"},
                 {"name": "Printer", "ip": "192.168.1.50", "type": "printer"}]}
Device types: mesh, printer, camera, smart, tv, computer, phone, other.
"""

import argparse
import concurrent.futures as cf
import json
import os
import platform
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "1.0"
HERE = Path(__file__).resolve().parent
SITE_DIR = HERE.parent / "fix"          # the website, served from the same port
ONLINE_SITE = "https://gagagaaaaga.github.io"   # the only other website allowed to read the status
ONLINE_GUIDES = ONLINE_SITE + "/fix/"
REUSE_SECONDS = 10                      # "Check again" reuses a result this fresh
IS_WIN = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"

# Public servers used as "is the internet there?" landmarks. Two providers, so
# one of them having a bad day isn't mistaken for your internet being down.
INTERNET_HOSTS = [("1.1.1.1", "Cloudflare"), ("8.8.8.8", "Google")]
DNS_NAMES = ["google.com", "cloudflare.com", "microsoft.com"]
WEB_CHECK = "http://connectivitycheck.gstatic.com/generate_204"  # answers "204 No Content"

GUIDE_FOR_TYPE = {
    "mesh": "mesh-offline", "extender": "mesh-offline",
    "printer": "printer-offline",
    "camera": "smart-device-offline", "doorbell": "smart-device-offline", "smart": "smart-device-offline",
    "tv": "tv-streaming",
}


# ----------------------------------------------------------------------------
# Low-level probes. Each one answers a single yes/no question with evidence.
# ----------------------------------------------------------------------------

def ping_once(host, timeout=1.0):
    """Ping a host once with the system ping command. Returns ms, or None if no reply.
    Raises FileNotFoundError when there's no ping command (we fall back to TCP)."""
    if IS_WIN:
        cmd = ["ping", "-n", "1", "-w", str(int(timeout * 1000)), host]
    elif IS_MAC:
        cmd = ["ping", "-c", "1", "-W", str(int(timeout * 1000)), host]
    else:
        cmd = ["ping", "-c", "1", "-W", str(max(1, int(timeout))), host]
    start = time.monotonic()
    out = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 2,
                         creationflags=0x08000000 if IS_WIN else 0)  # no console flash on Windows
    if out.returncode != 0 or "unreachable" in out.stdout.lower():
        return None
    m = re.search(r"time[=<]\s*([\d.]+)", out.stdout)
    return float(m.group(1)) if m else (time.monotonic() - start) * 1000


def tcp_probe(host, ports=(443, 80, 53), timeout=1.0):
    """Knock on a few common ports. A host that answers *or refuses* is alive;
    only silence (timeout) means it's unreachable. Works without ping or admin rights."""
    for port in ports:
        start = time.monotonic()
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return (time.monotonic() - start) * 1000
        except ConnectionRefusedError:
            return (time.monotonic() - start) * 1000
        except OSError:
            continue
    return None


_HAVE_PING = None


def reach(host, tries=3, ports=(443, 80, 53)):
    """Probe a host several times. Returns {"ok", "loss", "ms", "method"}."""
    global _HAVE_PING
    times = []
    method = "ping"
    for _ in range(tries):
        ms = None
        if _HAVE_PING is not False:
            try:
                ms = ping_once(host)
                _HAVE_PING = True
            except (FileNotFoundError, PermissionError):
                _HAVE_PING = False
            except subprocess.TimeoutExpired:
                ms = None
        if _HAVE_PING is False or ms is None:
            tcp = tcp_probe(host, ports)
            if tcp is not None:
                ms, method = tcp, "tcp"
        times.append(ms)
    good = [t for t in times if t is not None]
    return {
        "ok": bool(good),
        "loss": round(100 * (len(times) - len(good)) / len(times)),
        "ms": round(sum(good) / len(good), 1) if good else None,
        "method": method,
    }


def resolve(name, timeout=3.0):
    """Look a name up in DNS with a timeout. Returns ms or None."""
    start = time.monotonic()
    with cf.ThreadPoolExecutor(1) as ex:
        fut = ex.submit(socket.getaddrinfo, name, 443)
        try:
            fut.result(timeout=timeout)
            return round((time.monotonic() - start) * 1000, 1)
        except Exception:
            return None


def web_check(timeout=5.0):
    """Load a tiny page that should come back empty with code 204.
    Anything else means a sign-in page, block or filter is in the way."""
    try:
        req = urllib.request.Request(WEB_CHECK, headers={"User-Agent": "home-network-doctor"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return {"ok": r.status == 204, "code": r.status}
    except Exception as e:  # noqa: BLE001 - any failure is the answer
        return {"ok": False, "code": None, "error": type(e).__name__}


def local_ip():
    """This computer's address on the home network (no packets are sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("1.1.1.1", 53))
            ip = s.getsockname()[0]
            return None if ip.startswith("0.") else ip
    except OSError:
        return None


def default_gateway():
    """The router's address: where this computer sends everything not on the LAN."""
    try:
        if IS_WIN:
            out = subprocess.run(["route", "print", "-4", "0.0.0.0"], capture_output=True, text=True,
                                 creationflags=0x08000000).stdout
            m = re.search(r"0\.0\.0\.0\s+0\.0\.0\.0\s+(\d+\.\d+\.\d+\.\d+)", out)
            return m.group(1) if m else None
        if IS_MAC:
            out = subprocess.run(["route", "-n", "get", "default"], capture_output=True, text=True).stdout
            m = re.search(r"gateway:\s*(\d+\.\d+\.\d+\.\d+)", out)
            return m.group(1) if m else None
        with open("/proc/net/route") as f:  # Linux: hex, little-endian
            for line in f.readlines()[1:]:
                p = line.split()
                if p[1] == "00000000" and int(p[3], 16) & 2:
                    return socket.inet_ntoa(bytes.fromhex(p[2])[::-1])
    except Exception:  # noqa: BLE001
        pass
    return None


def neighbours():
    """Devices this computer has recently talked to on the LAN (the ARP table)."""
    found = {}
    try:
        if not IS_WIN and not IS_MAC and os.path.exists("/proc/net/arp"):
            with open("/proc/net/arp") as f:
                for line in f.readlines()[1:]:
                    p = line.split()
                    if p[3] != "00:00:00:00:00:00":
                        found[p[0]] = p[3]
        else:
            out = subprocess.run(["arp", "-a"], capture_output=True, text=True,
                                 creationflags=0x08000000 if IS_WIN else 0).stdout
            for m in re.finditer(r"(\d+\.\d+\.\d+\.\d+)\)?\s+(?:at\s+)?([0-9a-fA-F]{1,2}([:-])(?:[0-9a-fA-F]{1,2}\3){4}[0-9a-fA-F]{1,2})", out):
                ip, mac = m.group(1), m.group(2).lower().replace("-", ":")
                if not ip.endswith(".255") and not ip.startswith(("224.", "239.")) and mac != "ff:ff:ff:ff:ff:ff":
                    found[ip] = mac
    except Exception:  # noqa: BLE001
        pass
    return found


def wifi_info():
    """Wi-Fi name and signal strength (0-100), best effort on each OS."""
    try:
        if IS_WIN:
            out = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True,
                                 creationflags=0x08000000).stdout
            ssid = re.search(r"^\s*SSID\s*:\s*(.+)$", out, re.M)
            sig = re.search(r"^\s*Signal\s*:\s*(\d+)%", out, re.M)
            if sig:
                return {"ssid": ssid.group(1).strip() if ssid else None, "signal": int(sig.group(1))}
        elif not IS_MAC:
            out = subprocess.run(["nmcli", "-t", "-f", "ACTIVE,SIGNAL,SSID", "dev", "wifi"],
                                 capture_output=True, text=True, timeout=5).stdout
            for line in out.splitlines():
                active, sig, ssid = (line.split(":", 2) + ["", ""])[:3]
                if active == "yes":
                    return {"ssid": ssid or None, "signal": int(sig)}
    except Exception:  # noqa: BLE001
        pass
    return None  # wired, macOS, or no Wi-Fi tools: skip the check


def hostname_for(ip):
    try:
        return socket.gethostbyaddr(ip)[0].split(".")[0]
    except Exception:  # noqa: BLE001
        return None


# ----------------------------------------------------------------------------
# One full check: gather evidence, then diagnose.
# ----------------------------------------------------------------------------

def load_config():
    path = HERE / "netdoctor.json"
    if path.exists():
        try:
            return json.loads(path.read_text())
        except ValueError as e:
            print(f"Couldn't read {path.name}: {e}", file=sys.stderr)
    return {}


def agent_status():
    """What the AI agent is studying right now, for the website's "AI agent training" box.

    The agent is a separate program (Fixer's study loop) that writes its progress to a small JSON
    file. netdoctor.json says where: "agent_status": "C:/path/to/status.json". We only read it."""
    path = load_config().get("agent_status")
    if not path:
        return {"available": False}
    for _ in range(3):  # the agent may be replacing the file at this very moment
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            beat = data.get("beat") or 0
            # It refreshes "beat" every few seconds. Silence means it was closed or the PC slept.
            if data.get("state") != "stopped" and time.time() - beat > 180:
                data["state"] = "stopped"
            return dict(data, available=True)
        except (OSError, ValueError, AttributeError, TypeError):
            time.sleep(0.1)
    return {"available": False}


def gather(config):
    """Run every probe in parallel and return the raw evidence."""
    ip, gw = local_ip(), default_gateway()
    devices = config.get("devices", [])
    with cf.ThreadPoolExecutor(16) as ex:
        f_gw = ex.submit(reach, gw) if gw else None
        f_net = {h: ex.submit(reach, h, 3, (443, 53)) for h, _ in INTERNET_HOSTS}
        f_dns = {n: ex.submit(resolve, n) for n in DNS_NAMES}
        f_web = ex.submit(web_check)
        f_wifi = ex.submit(wifi_info)
        f_dev = {d["ip"]: ex.submit(reach, d["ip"], 2) for d in devices if d.get("ip")}
        ev = {
            "time": time.time(),
            "local_ip": ip,
            "gateway": gw,
            "router": f_gw.result() if f_gw else None,
            "internet": {h: f.result() for h, f in f_net.items()},
            "dns": {n: f.result() for n, f in f_dns.items()},
            "web": f_web.result(),
            "wifi": f_wifi.result(),
            "devices": [dict(d, **f_dev[d["ip"]].result()) for d in devices if d.get("ip")],
        }
    seen = neighbours()
    known = {d["ip"] for d in devices}
    ev["discovered"] = [{"ip": k, "mac": v} for k, v in sorted(seen.items(), key=lambda kv: tuple(int(x) for x in kv[0].split(".")))
                        if k not in known and k != gw]
    return ev


def diagnose(ev):
    """Turn evidence into plain-language findings. Each rule asks the next
    question down the chain, so the first broken link explains the rest."""
    problems, checks = [], []

    def check(name, state, detail):
        checks.append({"name": name, "state": state, "detail": detail})

    def problem(level, guide, title, explain, evidence):
        problems.append({"level": level, "guide": guide, "title": title, "explain": explain, "evidence": evidence})

    net_ok = [h for h, r in ev["internet"].items() if r["ok"]]
    dns_ok = [n for n, ms in ev["dns"].items() if ms is not None]
    router = ev["router"]

    # 1. Is this computer on a network at all?
    if not ev["local_ip"] or not ev["gateway"]:
        check("This computer", "down", "No network connection")
        problem("down", "router-down", "This computer isn't connected to your network",
                "The computer running the monitor has no network address or can't find the router. Either its Wi-Fi or cable is off, or the router has stopped handing out connections.",
                "No IP address or default gateway on this computer.")
    else:
        check("This computer", "ok", f"Connected as {ev['local_ip']}")

    # 2. Wi-Fi signal (only when we could read it)
    wifi = ev.get("wifi")
    if wifi:
        name = f" on “{wifi['ssid']}”" if wifi.get("ssid") else ""
        if wifi["signal"] < 40:
            check("Wi-Fi signal", "warn", f"Weak, {wifi['signal']}%{name}")
            problem("warn", "slow-wifi", "Weak Wi-Fi signal where this computer is",
                    "The signal is weak enough to cause slow speeds and drop-outs in this spot. Moving the router, the computer, or adding a mesh point usually fixes it.",
                    f"Signal strength {wifi['signal']}%.")
        else:
            check("Wi-Fi signal", "ok", f"{wifi['signal']}%{name}")

    # 3. The router
    if ev["gateway"]:
        if router["ok"]:
            state = "warn" if router["loss"] >= 34 or (router["ms"] or 0) > 60 else "ok"
            check("Router", state, f"{ev['gateway']} answered in {router['ms']} ms, {router['loss']}% lost")
            if state == "warn":
                problem("warn", "unstable-connection", "The connection to your router is unreliable",
                        "The router is answering, but slowly or not every time. That's inside your home: usually Wi-Fi interference, distance, or a router that needs a restart.",
                        f"Router replies: {router['ms']} ms average, {router['loss']}% lost.")
        elif net_ok:
            check("Router", "ok", f"{ev['gateway']} ignores test pings, but traffic passes through it fine")
        else:
            check("Router", "down", f"{ev['gateway']} is not responding")
            problem("down", "router-down", "Your router isn't responding",
                    "This computer can't reach the router at all, so nothing in the house can get online through it. The router is probably off, frozen, or has lost power. A restart fixes this most of the time.",
                    f"No reply from {ev['gateway']} ({router['loss']}% lost), and the internet is unreachable too.")

    # 4. The internet beyond the router (modem / provider)
    router_fine = bool(ev["gateway"]) and (router["ok"] or net_ok)
    if net_ok:
        worst = max(ev["internet"].values(), key=lambda r: (r["loss"], r["ms"] or 0))
        avg = [r["ms"] for r in ev["internet"].values() if r["ms"]]
        avg_ms = round(sum(avg) / len(avg)) if avg else None
        unstable = worst["loss"] >= 34 or (avg_ms or 0) > 200
        check("Internet", "warn" if unstable else "ok", f"Reachable, about {avg_ms} ms, {worst['loss']}% lost")
        if unstable and not any(p["guide"] == "unstable-connection" for p in problems):
            problem("warn", "unstable-connection", "Your internet is up but unstable",
                    "The router is answering quickly, but replies from the internet are slow or missing. That points past your home: the modem, the line, or your provider. Calls and games will lag.",
                    f"Internet replies: about {avg_ms} ms, up to {worst['loss']}% lost.")
    else:
        check("Internet", "down", "Not reachable")
        if router_fine:
            problem("down", "internet-down", "Your router is on, but the internet is out",
                    "Everything inside your home is working: the router answers. But nothing gets past it. That means the modem, the line coming into the house, or your provider is down. Check for an outage, then restart the modem and router.",
                    f"Router {ev['gateway']} answers, but {', '.join(h for h, _ in INTERNET_HOSTS)} don't.")

    # 5. DNS: the internet's phone book
    if net_ok:
        if not dns_ok:
            check("DNS (website names)", "down", "Names aren't resolving")
            problem("down", "dns-problem", "The internet is up, but website names aren't working (DNS)",
                    "Your connection reaches the internet, but looking up names like google.com fails, so browsers say “server not found”. Restarting the router or switching it to 1.1.1.1 / 8.8.8.8 usually fixes it.",
                    "Public servers answer by number, but every name lookup failed.")
        elif len(dns_ok) < len(DNS_NAMES):
            check("DNS (website names)", "warn", f"{len(dns_ok)} of {len(DNS_NAMES)} lookups worked")
        else:
            slow = max(ev["dns"].values())
            check("DNS (website names)", "warn" if slow > 1000 else "ok", f"Working, slowest lookup {slow} ms")
    else:
        check("DNS (website names)", "skip", "Skipped: no internet")

    # 6. Websites actually load (catches sign-in pages and blocks)
    if net_ok and dns_ok:
        if ev["web"]["ok"]:
            check("Websites", "ok", "Test page loaded normally")
        else:
            check("Websites", "warn", "Test page didn't load normally")
            problem("warn", "dns-problem", "Websites aren't loading normally",
                    "The internet and DNS work, but a test page came back wrong or not at all. A hotel-style sign-in page, parental filter, VPN or security app may be in the way.",
                    f"Expected code 204, got {ev['web'].get('code') or ev['web'].get('error')}.")
    else:
        check("Websites", "skip", "Skipped")

    # 7. Your named devices
    for d in ev["devices"]:
        label = d.get("name") or d["ip"]
        if d["ok"]:
            check(label, "ok", f"{d['ip']} online, {d['ms']} ms")
        elif router_fine:
            check(label, "warn", f"{d['ip']} not responding")
            guide = GUIDE_FOR_TYPE.get(d.get("type", ""), "device-offline")
            problem("warn", guide, f"{label} is offline",
                    f"Your network is working, but {label} isn't answering. It may be unplugged, out of Wi-Fi range, or need to be restarted or reconnected.",
                    f"No reply from {d['ip']}.")
        else:
            check(label, "skip", "Can't check while the router is down")

    level = "down" if any(p["level"] == "down" for p in problems) else "warn" if problems else "ok"
    headline = {
        "ok": "Everything looks good. No major problems on your home network.",
        "warn": problems[0]["title"] if problems else "",
        "down": next((p["title"] for p in problems if p["level"] == "down"), ""),
    }[level]
    return {"level": level, "headline": headline, "problems": problems, "checks": checks}


# ----------------------------------------------------------------------------
# Demo scenarios: realistic fake evidence so the page can be shown safely.
# ----------------------------------------------------------------------------

def simulated(scenario):
    ok = lambda ms: {"ok": True, "loss": 0, "ms": ms, "method": "ping"}  # noqa: E731
    dead = {"ok": False, "loss": 100, "ms": None, "method": "ping"}
    ev = {
        "time": time.time(), "local_ip": "192.168.1.23", "gateway": "192.168.1.1",
        "router": ok(3.1), "internet": {"1.1.1.1": ok(18.4), "8.8.8.8": ok(21.0)},
        "dns": {n: 24.0 for n in DNS_NAMES}, "web": {"ok": True, "code": 204},
        "wifi": {"ssid": "HomeWiFi", "signal": 78},
        "devices": [
            dict(name="Upstairs mesh point", ip="192.168.1.3", type="mesh", **ok(6.2)),
            dict(name="Printer", ip="192.168.1.50", type="printer", **ok(9.8)),
            dict(name="Front door camera", ip="192.168.1.61", type="camera", **ok(14.5)),
            dict(name="Living room TV", ip="192.168.1.72", type="tv", **ok(5.0)),
        ],
        "discovered": [{"ip": "192.168.1.30", "mac": "a4:83:e7:12:34:56"}, {"ip": "192.168.1.44", "mac": "3c:22:fb:ab:cd:ef"}],
        "simulated": scenario,
    }
    if scenario == "router-down":
        ev["router"] = dead
        ev["internet"] = {h: dead for h in ev["internet"]}
        ev["dns"] = {n: None for n in DNS_NAMES}
        ev["web"] = {"ok": False, "code": None}
        ev["devices"] = [dict(d, **dead) for d in ev["devices"]]
    elif scenario == "internet-down":
        ev["internet"] = {h: dead for h in ev["internet"]}
        ev["dns"] = {n: None for n in DNS_NAMES}
        ev["web"] = {"ok": False, "code": None}
    elif scenario == "dns":
        ev["dns"] = {n: None for n in DNS_NAMES}
        ev["web"] = {"ok": False, "code": None}
    elif scenario == "unstable":
        ev["internet"] = {"1.1.1.1": {"ok": True, "loss": 33, "ms": 240.0, "method": "ping"},
                          "8.8.8.8": {"ok": True, "loss": 67, "ms": 310.0, "method": "ping"}}
    elif scenario == "device-offline":
        ev["devices"][2] = dict(ev["devices"][2], **dead)
    elif scenario == "weak-wifi":
        ev["wifi"]["signal"] = 28
    return ev


# ----------------------------------------------------------------------------
# History, background loop and web server
# ----------------------------------------------------------------------------

class Monitor:
    def __init__(self, interval, scenario=None):
        self.interval, self.scenario = interval, scenario
        self.lock = threading.Lock()
        self.check_lock = threading.Lock()  # one check at a time
        self.status = None
        self.history = []          # incidents: {title, guide, level, start, end}
        self.log_path = HERE / "netdoctor-history.jsonl"

    def recent(self, max_age):
        """The latest result if it's fresh enough, otherwise a new check. Requests that
        arrive during a check wait for it and share its result."""
        with self.check_lock:
            with self.lock:
                status = self.status
            if status and time.time() - status["checked_at"] < max_age:
                return status
            return self.run_once()

    def run_once(self):
        ev = simulated(self.scenario) if self.scenario else gather(load_config())
        report = diagnose(ev)
        report.update(evidence=ev, checked_at=ev["time"], interval=self.interval, version=VERSION)
        with self.lock:
            self._track(report)
            report["history"] = list(reversed(self.history[-30:]))
            self.status = report
        return report

    def _track(self, report):
        """Open an incident when a problem appears, close it when it clears."""
        now = report["checked_at"]
        current = {p["title"]: p for p in report["problems"]}
        for inc in self.history:
            if inc["end"] is None and inc["title"] not in current:
                inc["end"] = now
                self._log(inc)
        open_titles = {i["title"] for i in self.history if i["end"] is None}
        for title, p in current.items():
            if title not in open_titles:
                self.history.append({"title": title, "guide": p["guide"], "level": p["level"], "start": now, "end": None})
                print(time.strftime("%H:%M:%S"), "PROBLEM:", title, flush=True)

    def _log(self, inc):
        if self.scenario:
            return
        try:
            with open(self.log_path, "a") as f:
                f.write(json.dumps(inc) + "\n")
        except OSError:
            pass
        print(time.strftime("%H:%M:%S"), "CLEARED:", inc["title"], flush=True)

    def loop(self):
        while True:
            try:
                self.recent(0)
            except Exception as e:  # keep monitoring no matter what
                print("check failed:", e, file=sys.stderr)
            time.sleep(self.interval)


def make_handler(monitor):
    site = SITE_DIR if SITE_DIR.exists() else None

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=str(site or SITE_DIR), **kw)

        def end_headers(self):
            # Let the online copy of the site, and no other website, read the status.
            self.send_header("Vary", "Origin")
            if self.headers and self.headers.get("Origin") == ONLINE_SITE:
                self.send_header("Access-Control-Allow-Origin", ONLINE_SITE)
                self.send_header("Access-Control-Allow-Private-Network", "true")
            super().end_headers()

        def host_ok(self):
            """Answer only when asked for by this computer's own address, so another
            website can't point its name here and read the answers."""
            port = self.server.server_address[1]
            mine = {"localhost", "127.0.0.1", self.connection.getsockname()[0]}
            allowed = {f"{h}:{port}" for h in mine} | (mine if port == 80 else set())
            if (self.headers.get("Host") or "").lower() in allowed:
                return True
            self.send_error(403, "Open this page by its address")
            return False

        def do_HEAD(self):
            if not self.host_ok():
                return
            if not site:
                self.send_error(404)
                return
            super().do_HEAD()

        def do_OPTIONS(self):
            if not self.host_ok():
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Methods", "GET")
            self.end_headers()

        def do_GET(self):
            if not self.host_ok():
                return
            path = self.path.split("?")[0]
            if path in ("/api/status", "/api/check"):
                fresh = path == "/api/check" or monitor.status is None
                status = monitor.recent(REUSE_SECONDS) if fresh else monitor.status
                body = json.dumps(status).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/api/agent":
                body = json.dumps(agent_status()).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return
            if path == "/" and not site:
                self.send_response(302)
                self.send_header("Location", ONLINE_GUIDES + "?monitor=" + f"http://{self.headers.get('Host')}")
                self.end_headers()
                return
            if not site:  # never serve this folder: it holds your settings and history
                self.send_error(404)
                return
            super().do_GET()

        def log_message(self, *a):
            pass

    return Handler


def print_report(r):
    icons = {"ok": "✔", "warn": "!", "down": "✘", "skip": "-"}
    print("\n" + {"ok": "ALL CLEAR", "warn": "WARNING", "down": "PROBLEM"}[r["level"]] + ": " + r["headline"])
    print("-" * 64)
    for c in r["checks"]:
        print(f" {icons[c['state']]} {c['name']:<22} {c['detail']}")
    for p in r["problems"]:
        print(f"\n {p['title']}\n   {p['explain']}\n   Evidence: {p['evidence']}\n   Fix steps: {ONLINE_GUIDES}#/p/{p['guide']}")
    print()


def main():
    ap = argparse.ArgumentParser(description="Watch your home network and explain what's wrong.")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1", help="network address to listen on (default: this computer only)")
    ap.add_argument("--phones", action="store_true", help="let phones and laptops on your Wi-Fi open the page (same as --host 0.0.0.0)")
    ap.add_argument("--interval", type=int, default=30, help="seconds between checks")
    ap.add_argument("--once", action="store_true", help="run one check, print it, and exit")
    ap.add_argument("--json", action="store_true", help="with --once, print raw JSON")
    ap.add_argument("--simulate", choices=["ok", "router-down", "internet-down", "dns", "unstable", "device-offline", "weak-wifi"],
                    help="show a pretend problem (for demos and testing)")
    args = ap.parse_args()
    if args.phones:
        args.host = "0.0.0.0"

    mon = Monitor(args.interval, args.simulate)
    if args.once:
        r = mon.run_once()
        print(json.dumps(r, indent=2) if args.json else "", end="")
        if not args.json:
            print_report(r)
        sys.exit(0 if r["level"] == "ok" else 1)

    threading.Thread(target=mon.loop, daemon=True).start()
    server = ThreadingHTTPServer((args.host, args.port), make_handler(mon))
    ip = local_ip() or "localhost"
    print(f"Home Network Doctor is watching your network (every {args.interval}s).")
    if args.host in ("0.0.0.0", "127.0.0.1", "localhost"):
        print(f"  On this computer:      http://localhost:{args.port}")
    if args.host == "0.0.0.0":
        print(f"  On a phone on Wi-Fi:   http://{ip}:{args.port}")
    elif args.host in ("127.0.0.1", "localhost"):
        print("  To open it on phones:  stop this and start it again with --phones")
    else:
        print(f"  Open:                  http://{args.host}:{args.port}")
    print("Press Ctrl+C to stop.\n")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
