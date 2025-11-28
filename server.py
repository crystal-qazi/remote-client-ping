# from flask import Flask, jsonify, send_file, render_template, request, render_template_string
# import os, glob, datetime
# from pathlib import Path
# import re

from flask import Flask, jsonify, send_file, render_template, request, render_template_string
import os, glob, datetime
from pathlib import Path
import re
import threading  
import time

app = Flask(__name__)
AGENTS = {}

LOG_DIR = os.path.join("ping_logs")
os.makedirs(LOG_DIR, exist_ok=True)

API_KEY = os.environ.get("API_KEY", "YOUR_SECRET_KEY_HERE")

def safe_name(name: str) -> str:
    """Sanitize strings for filenames/identifiers."""
    return re.sub(r'[^A-Za-z0-9_-]', '_', name)

def authenticate(req):
    key = req.headers.get("Authorization")
    return key == f"Bearer {API_KEY}"

@app.route("/")
def dashboard():
    return render_template("dashboard.html")

@app.route("/pc/<name>")
def pc_detail(name):
    return render_template("pc_detail.html", name=name)

@app.route("/agent/targets.json")
def get_targets():
    return send_file("targets.json")



def cleanup_stale_agents():
    while True:
        now = datetime.datetime.now()
        to_delete = []
        for pc, data in AGENTS.items():
            last_seen = data.get("last_seen_dt")
            if last_seen and (now - last_seen).total_seconds() > 3600:  # 1h
                to_delete.append(pc)
        for pc in to_delete:
            del AGENTS[pc]
        time.sleep(300)  # every 5 min

threading.Thread(target=cleanup_stale_agents, daemon=True).start()



# def check_agent_status(agent, offline_after_seconds=30):
#     """Return True if agent is considered online, False if stale."""
#     last_seen = agent.get("last_seen_dt")
#     if not last_seen:
#         return False
#     delta = datetime.datetime.now() - last_seen
#     return delta.total_seconds() < offline_after_seconds

# @app.route("/api/agents")
# def api_agents():
#     result = {}
#     for pc, data in AGENTS.items():
#         data_copy = data.copy()
#         data_copy["online"] = check_agent_status(data)
#         # Optionally, mark stale target statuses as DOWN
#         if not data_copy["online"]:
#             for t in data_copy.get("status", {}):
#                 data_copy["status"][t]["status"] = "DOWN"
#         result[pc] = data_copy
#     return jsonify(result)

def is_agent_online(agent, timeout_seconds=30):
    last_seen = agent.get("last_seen_dt")
    if not last_seen:
        return False
    delta = datetime.datetime.now() - last_seen
    return delta.total_seconds() < timeout_seconds

@app.route("/api/agents")
def api_agents():
    result = {}
    for pc, data in AGENTS.items():
        data_copy = data.copy()
        online = is_agent_online(data)
        data_copy["online"] = online

        # Update targets if agent offline
        status = data_copy.get("status", {})
        for t in status:
            if not online:
                status[t]["status"] = "DOWN"
        data_copy["status"] = status

        result[pc] = data_copy
    return jsonify(result)


@app.route("/api/pc/<name>")
def api_pc(name):
    return jsonify(AGENTS.get(name, {"online": False, "last_seen": None, "status": {}}))

@app.route("/report", methods=["POST"])
def report():
    if not authenticate(request):
        return "Unauthorized", 401
    if not request.is_json:
        return "Request must be JSON", 400
    data = request.get_json().get("data")
    if not data or "pc" not in data:
        return "Invalid data", 400
    pc_name = safe_name(data["pc"])
    AGENTS[pc_name] = data.copy()
    # AGENTS[pc_name]["last_seen"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    AGENTS[pc_name]["last_seen_dt"] = datetime.datetime.now()

    AGENTS[pc_name]["online"] = True
    return "OK", 200

@app.route("/upload_log", methods=["POST"])
def upload_log():
    if not authenticate(request):
        return "Unauthorized", 401
    data = request.get_json()
    if not isinstance(data, dict):
        return "Invalid JSON", 400

    pc = safe_name(data.get("pc", ""))
    target = safe_name(data.get("target", ""))
    content = data.get("log", "")

    if not all([pc, target, content]):
        return "Missing fields", 400

    if len(content) > 1024*1024:  # 1 MB limit
        return "Log too large", 400

    today = datetime.datetime.now().strftime("%Y-%m-%d")
    filename = f"{pc}_{target}_{today}.log"
    file_path = Path(LOG_DIR) / filename

    # Extra check to prevent path traversal
    if not file_path.resolve().is_relative_to(Path(LOG_DIR).resolve()):
        return "Invalid path", 400

    with open(file_path, "w", encoding="utf-8") as f:
        f.write(content)

    return "OK", 200

@app.route("/logs/<pc>")
def list_logs(pc):
    pc_safe = safe_name(pc)
    files = glob.glob(os.path.join(LOG_DIR, f"{pc_safe}_*.log"))
    html = "<ul>"
    for f in files:
        target = os.path.basename(f).split("_")[1].replace("_", ".")
        # Get file date/time
        mtime = os.path.getmtime(f)      # Unix timestamp
        dt = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d")
        html += f'<li><a href="/download/{pc}/{target}_{dt}">{target}_{dt}</a> — {dt}</li>'
        # html += f'<li><a href="/download/{pc}/{target}">{target}</a>Date  — {dt}</li>'
        
    html += "</ul>"
    return render_template_string(html)

    

# @app.route("/download/<pc>/<target>/<date>")
# def download_log(pc, target):
#     pc_safe = safe_name(pc)
#     target_safe = safe_name(target)
#     today = datetime.datetime.now().strftime("%Y-%m-%d")
#     dt = datetime.datetime.fromtimestamp(mtime).strftime("%Y-%m-%d")
#     filename = f"{pc_safe}_{target_safe}_{dt}.log"
#     print(filename)
#     file_path = Path(LOG_DIR) / filename

#     if not file_path.resolve().is_relative_to(Path(LOG_DIR).resolve()):
#         return "Invalid path", 400

#     if file_path.exists():
#         return send_file(file_path, as_attachment=True)
#     return "Log not found", 404


@app.route("/download/<pc>/<date>")
def download_log(pc, date):
    pc_safe = safe_name(pc)
    date_safe = safe_name(date)

    # Correct filename format: pc-date.log
    filename = f"{pc_safe}_{date_safe}.log"
    print("Trying to download:", filename)

    file_path = Path(LOG_DIR) / filename

    # Security check
    if not file_path.resolve().is_relative_to(Path(LOG_DIR).resolve()):
        return "Invalid path", 400

    if file_path.exists():
        return send_file(file_path, as_attachment=True)

    return "Log not found", 404


@app.route("/heartbeat", methods=["POST"])
def heartbeat():
    if not authenticate(request):
        return "Unauthorized", 401
    data = request.json
    pc = safe_name(data.get("pc", ""))
    if pc:
        AGENTS.setdefault(pc, {"status": {}, "online": True, "last_seen": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
        AGENTS[pc]["online"] = True
        AGENTS[pc]["last_seen"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return "OK"

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5256)
