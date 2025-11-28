import os
import time
import json
import sqlite3
import socket
import subprocess
import requests
from Crypto.Cipher import AES
import base64
import threading
import datetime

# ---------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------
SERVER = "http://172.30.7.64:5256"
REPORT_ENDPOINT = f"{SERVER}/report"
UPLOAD_LOG_ENDPOINT = f"{SERVER}/upload_log"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
KEY = b"12345678901234567890123456789012"  # AES-256

QUEUEDB = os.path.join(BASE_DIR, "queue.db")
LOG_DIR = os.path.join(BASE_DIR, "ping_logs")
os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(os.path.join(BASE_DIR, "logs"), exist_ok=True)

NAME = socket.gethostname()

TARGETS = {
    "Cloudflare": "1.1.1.1",
    "Gateway": "172.30.4.1",
    "DMS": "172.30.15.193",
    "EMR": "emr.lnh.org",
    "EMR_training": "1.1.1.1"
}

PING_INTERVAL = 2  # seconds
UPLOAD_INTERVAL = 30  # seconds

# ---------------------------------------------------------
# IN-MEMORY STORAGE
# ---------------------------------------------------------
latency_history = {name: [] for name in TARGETS}
output_history = {name: "" for name in TARGETS}
status_memory = {name: {"status": "Waiting...", "latency": None, "output": ""} for name in TARGETS}
lock = threading.Lock()

# ---------------------------------------------------------
# ENCRYPT FUNCTION
# ---------------------------------------------------------
def encrypt_data(data):
    cipher = AES.new(KEY, AES.MODE_EAX)
    ciphertext, tag = cipher.encrypt_and_digest(data.encode())
    return base64.b64encode(cipher.nonce + tag + ciphertext).decode()

# ---------------------------------------------------------
# LOGGING
# ---------------------------------------------------------
def log(message):
    logfile = os.path.join(BASE_DIR, "logs", "agent.log")
    with open(logfile, "a") as f:
        f.write(f"[{datetime.datetime.now()}] {message}\n")

# ---------------------------------------------------------
# QUEUEING (OFFLINE SUPPORT)
# ---------------------------------------------------------
def queue_save(data):
    conn = sqlite3.connect(QUEUEDB)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS queue (data TEXT)")
    c.execute("INSERT INTO queue VALUES (?)", (data,))
    conn.commit()
    conn.close()

def queue_flush():
    conn = sqlite3.connect(QUEUEDB)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS queue (data TEXT)")
    rows = c.fetchall()
    for row in rows:
        try:
            requests.post(REPORT_ENDPOINT, json={"data": row[0]}, timeout=3)
            c.execute("DELETE FROM queue WHERE data=?", (row[0],))
        except:
            break
    conn.commit()
    conn.close()

# ---------------------------------------------------------
# LOG UPLOAD
# ---------------------------------------------------------
def get_log_filename(pc_name, target_name):
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    safe_pc = pc_name.replace(" ", "_")
    safe_target = target_name.replace(".", "_")
    return os.path.join(LOG_DIR, f"{safe_pc}_{safe_target}_{today}.log")

def upload_log(pc_name, target_name):
    log_file = get_log_filename(pc_name, target_name)
    if os.path.exists(log_file):
        with open(log_file, "r") as f:
            content = f.read()
        try:
            requests.post(UPLOAD_LOG_ENDPOINT, json={
                "pc": pc_name,
                "target": target_name,
                "log": content
            }, timeout=3)
        except:
            pass

# ---------------------------------------------------------
# PING FUNCTION
# ---------------------------------------------------------
def ping_target(pc_name, target_name, ip):
    while True:
        try:
            result = subprocess.run(["ping", "-n", "1", ip],
                                    stdout=subprocess.PIPE,
                                    stderr=subprocess.PIPE,
                                    text=True)
            output = result.stdout

            filtered_lines = [line for line in output.splitlines() if "reply from" in line.lower()]
            filtered_output = "\n".join(filtered_lines)

            log_file = get_log_filename(pc_name, target_name)
            with open(log_file, "a") as f:
                f.write(f"[{datetime.datetime.now()}]\n{filtered_output}\n\n")

            # Last latency
            latency = None
            for line in reversed(filtered_lines):
                if "time=" in line.lower() or "time<" in line.lower():
                    part = line.lower().split("time")[1].replace("=", "").replace("<", "")
                    latency = part.split("ms")[0].strip()
                    break

            success = len(filtered_lines) > 0
            with lock:
                status_memory[target_name]["status"] = "UP" if success else "DOWN"
                status_memory[target_name]["latency"] = latency
                status_memory[target_name]["output"] = filtered_output

        except Exception as e:
            log(f"Ping {target_name} failed: {e}")

        time.sleep(PING_INTERVAL)

# ---------------------------------------------------------
# START PING THREADS
# ---------------------------------------------------------
for target_name, ip in TARGETS.items():
    t = threading.Thread(target=ping_target, args=(NAME, target_name, ip), daemon=True)
    t.start()

# ---------------------------------------------------------
# MAIN LOOP (UPLOAD STATUS AND LOGS)
# ---------------------------------------------------------
last_upload = 0
while True:
    now = time.time()
    with lock:
        data_json = json.dumps({"pc": NAME, "status": status_memory})
    encrypted = encrypt_data(data_json)

    try:
        requests.post(REPORT_ENDPOINT, json={"data": encrypted}, timeout=3)
        queue_flush()
    except Exception:
        queue_save(encrypted)
        log("Offline packet saved")

    # Upload all target logs every UPLOAD_INTERVAL seconds
    if now - last_upload > UPLOAD_INTERVAL:
        for target_name in TARGETS:
            upload_log(NAME, target_name)
        last_upload = now

    time.sleep(PING_INTERVAL)
