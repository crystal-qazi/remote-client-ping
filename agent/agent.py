import os
import time
import json
import sqlite3
import socket
import subprocess
import requests
import threading
import datetime
import platform
import sys
import re
import ipaddress
from pathlib import Path

# ---------------- CONFIG ----------------
SERVER = "http://172.30.7.64:5256"
API_KEY = "YOUR_SECRET_KEY_HERE"
HEADERS = {"Authorization": f"Bearer {API_KEY}"}

REPORT_ENDPOINT = f"{SERVER}/report"
UPLOAD_LOG_ENDPOINT = f"{SERVER}/upload_log"
TARGETS_ENDPOINT = f"{SERVER}/agent/targets.json"

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

QUEUEDB = os.path.join(BASE_DIR, "queue.db")
LOG_DIR = os.path.join(BASE_DIR, "logs")
TARGETS_JSON_LOCAL = os.path.join(BASE_DIR, "targets.json")
os.makedirs(LOG_DIR, exist_ok=True)

NAME = socket.gethostname()
PING_INTERVAL = 1
UPLOAD_INTERVAL = 5
HEARTBEAT_INTERVAL = 10

lock = threading.Lock()
status_memory = {}

# ---------------- UTIL FUNCTIONS ----------------
def safe_name(name):
    return re.sub(r'[^A-Za-z0-9_-]', '_', name)

def log(message):
    logfile = os.path.join(LOG_DIR, "agent.log")
    with open(logfile, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.datetime.now()}] {message}\n")

def queue_save(data):
    conn = sqlite3.connect(QUEUEDB)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS queue (data TEXT)")
    c.execute("INSERT INTO queue VALUES (?)", (json.dumps(data),))
    conn.commit()
    conn.close()

def queue_flush():
    conn = sqlite3.connect(QUEUEDB)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS queue (data TEXT)")
    rows = c.execute("SELECT * FROM queue").fetchall()
    for row in rows:
        try:
            requests.post(REPORT_ENDPOINT, json={"data": json.loads(row[0])}, headers=HEADERS, timeout=3)
            c.execute("DELETE FROM queue WHERE data=?", (row[0],))
        except:
            break
    conn.commit()
    conn.close()

# ---------------- LOG FILES ----------------
def get_log_filename(pc_name, target_name):
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    return os.path.join(LOG_DIR, f"{safe_name(pc_name)}_{safe_name(target_name)}_{today}.log")

def upload_log(pc_name, target_name, max_size=1024*1024):
    log_file = get_log_filename(pc_name, target_name)
    if os.path.exists(log_file):
        with open(log_file, "r", encoding="utf-8") as f:
            content = f.read()[-max_size:]
        try:
            requests.post(
                UPLOAD_LOG_ENDPOINT,
                json={"pc": pc_name, "target": target_name, "log": content},
                headers=HEADERS, timeout=3
            )
        except Exception as e:
            log(f"Upload failed for {target_name}: {e}")

# ---------------- WINDOWS EVENT LOGS ----------------
def read_system_event_logs(max_events=20):
    if platform.system() != "Windows":
        return ""

    try:
        cmd = (
            'wevtutil qe System '
            '/q:"*[System[(EventID=6005 or EventID=6006 or EventID=6008)]]" '
            f'/f:text /c:{max_events}'
        )
        output = subprocess.check_output(cmd, shell=True, text=True)
        return output.strip()
    except Exception as e:
        log(f"Failed to read event logs: {e}")
        return ""

def save_event_log_to_file(pc_name):
    data = read_system_event_logs()
    if not data:
        return

    event_file = os.path.join(LOG_DIR, f"{safe_name(pc_name)}_event.log")
    with open(event_file, "a", encoding="utf-8") as f:
        f.write("\n===== EVENT LOG CHECK =====\n")
        f.write(f"[{datetime.datetime.now()}]\n")
        f.write(data + "\n")

def upload_event_log(pc_name, max_size=1024*1024):
    event_file = os.path.join(LOG_DIR, f"{safe_name(pc_name)}_event.log")
    if not os.path.exists(event_file):
        return

    with open(event_file, "r", encoding="utf-8") as f:
        content = f.read()[-max_size:]

    try:
        requests.post(
            UPLOAD_LOG_ENDPOINT,
            json={"pc": pc_name, "target": "system_event", "log": content},
            headers=HEADERS, timeout=3
        )
    except Exception as e:
        log(f"Event log upload failed: {e}")

# ---------------- PING ----------------
if platform.system() == "Windows":
    PING_PATH = r"C:\Windows\System32\ping.exe"
    PING_ARGS = ["-n", "1"]
    CREATE_NO_WINDOW_FLAG = subprocess.CREATE_NO_WINDOW
else:
    PING_PATH = "ping"
    PING_ARGS = ["-c", "1"]
    CREATE_NO_WINDOW_FLAG = 0

def ping_target(pc_name, target_name, ip):
    while True:
        try:
            result = subprocess.run(
                [PING_PATH] + PING_ARGS + [ip],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                creationflags=CREATE_NO_WINDOW_FLAG
            )
            output = result.stdout

            filtered_lines = []
            for line in output.splitlines():
                low = line.lower()
                if (
                    "reply from" in low or
                    "bytes=" in low or
                    "time=" in low or
                    "destination host unreachable" in low or
                    "request timed out" in low
                ):
                    filtered_lines.append(line)

            filtered_output = "\n".join(filtered_lines)

            # write log
            log_file = get_log_filename(pc_name, target_name)
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"[{datetime.datetime.now()}] PING OUTPUT: {filtered_output}\n")

            # latency detection
            latency = None
            for line in filtered_lines:
                low = line.lower()
                if "time=" in low:
                    try:
                        latency = low.split("time=")[1].split("ms")[0].strip()
                    except:
                        pass
                elif "time<" in low:
                    latency = "<1"

            success = any("reply from" in l.lower() for l in filtered_lines)

            # update memory
            with lock:
                status_memory[target_name] = {
                    "status": "UP" if success else "DOWN",
                    "latency": latency,
                    "output": filtered_output
                }

        except Exception as e:
            log(f"Ping failed for {target_name}: {e}")

        time.sleep(PING_INTERVAL)

# ---------------- TARGETS ----------------
def is_valid_target(target):
    try:
        ipaddress.ip_address(target)
        return True
    except:
        return bool(re.match(r"^[A-Za-z0-9.-]+$", target))

def fetch_targets_from_server():
    try:
        resp = requests.get(TARGETS_ENDPOINT, headers=HEADERS, timeout=3)
        if resp.status_code == 200:
            raw = resp.json()
            targets = {safe_name(name): addr for name, addr in raw.items() if is_valid_target(addr)}
            if targets:
                with open(TARGETS_JSON_LOCAL, "w", encoding="utf-8") as f:
                    json.dump(raw, f, indent=2)
                return targets
    except Exception as e:
        log(f"Failed to fetch targets: {e}")
    return None

def load_targets():
    targets = fetch_targets_from_server()
    if not targets and os.path.exists(TARGETS_JSON_LOCAL):
        try:
            raw = json.load(open(TARGETS_JSON_LOCAL, encoding="utf-8"))
            targets = {safe_name(name): addr for name, addr in raw.items() if is_valid_target(addr)}
        except:
            pass

    if not targets:
        targets = {"Cloudflare": "1.1.1.1", "Gateway": "172.30.4.1"}

    return targets

# ---------------- HEARTBEAT ----------------
def heartbeat_loop():
    while True:
        try:
            requests.post(
                f"{SERVER}/heartbeat",
                json={"pc": NAME, "status": "ONLINE"},
                headers=HEADERS, timeout=3
            )
        except Exception as e:
            log(f"Heartbeat failed: {e}")
        time.sleep(HEARTBEAT_INTERVAL)

# ---------------- MAIN ----------------
targets = load_targets()
status_memory = {t: {"status": "Waiting...", "latency": None, "output": ""} for t in targets}

# start threads
for t, ip in targets.items():
    threading.Thread(target=ping_target, args=(NAME, t, ip), daemon=True).start()

threading.Thread(target=heartbeat_loop, daemon=True).start()

log("SYSTEM START: " + datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

last_upload = 0

while True:
    now = time.time()

    with lock:
        data = {
            "pc": NAME,
            "status": status_memory,
            "online": True,
            "last_seen": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

    try:
        requests.post(REPORT_ENDPOINT, json={"data": data}, headers=HEADERS, timeout=3)
        queue_flush()
    except:
        queue_save(data)
        log("Offline packet saved")

    if now - last_upload > UPLOAD_INTERVAL:
        for t in targets:
            upload_log(NAME, t)

        save_event_log_to_file(NAME)
        upload_event_log(NAME)

        last_upload = now

    time.sleep(PING_INTERVAL)
