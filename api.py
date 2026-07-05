"""HTTP API wrapper for jobhunt CLI."""

from flask import Flask, request, jsonify
import sys
import io
from contextlib import redirect_stdout, redirect_stderr
from jobhunt.cli import main

app = Flask(__name__)

def run_command(argv):
    """Run a jobhunt CLI command and capture output."""
    stdout_capture = io.StringIO()
    stderr_capture = io.StringIO()
    
    try:
        with redirect_stdout(stdout_capture), redirect_stderr(stderr_capture):
            main(argv)
        return {
            "success": True,
            "stdout": stdout_capture.getvalue(),
            "stderr": stderr_capture.getvalue(),
        }
    except SystemExit as e:
        return {
            "success": e.code == 0,
            "stdout": stdout_capture.getvalue(),
            "stderr": stderr_capture.getvalue(),
            "exit_code": e.code,
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "stdout": stdout_capture.getvalue(),
            "stderr": stderr_capture.getvalue(),
        }

@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok"}), 200

@app.route("/apply", methods=["POST"])
def apply_job():
    """Apply to a job posting. POST with JSON: {"url": "...", "notes": "...", "force": false}"""
    data = request.get_json() or {}
    url = data.get("url")
    if not url:
        return jsonify({"error": "Missing 'url' in request body"}), 400
    
    argv = ["apply", url]
    if data.get("notes"):
        argv.extend(["--notes", data["notes"]])
    if data.get("force"):
        argv.append("--force")
    
    result = run_command(argv)
    return jsonify(result), 200 if result["success"] else 400

@app.route("/score", methods=["POST"])
def score_job():
    """Score a job posting without applying. POST with JSON: {"url": "..."}"""
    data = request.get_json() or {}
    url = data.get("url")
    if not url:
        return jsonify({"error": "Missing 'url' in request body"}), 400
    
    result = run_command(["score", url])
    return jsonify(result), 200 if result["success"] else 400

@app.route("/list", methods=["GET"])
def list_applications():
    """List tracked applications. Optional query param: status=applied|interviewing|..."""
    argv = ["list"]
    status = request.args.get("status")
    if status:
        argv.extend(["--status", status])
    
    result = run_command(argv)
    return jsonify(result), 200 if result["success"] else 400

@app.route("/show/<int:app_id>", methods=["GET"])
def show_application(app_id):
    """Show details of one application."""
    result = run_command(["show", str(app_id)])
    return jsonify(result), 200 if result["success"] else 400

@app.route("/status/<int:app_id>", methods=["POST"])
def update_status(app_id):
    """Update application status. POST with JSON: {"status": "applied|interviewing|..."}"""
    data = request.get_json() or {}
    status = data.get("status")
    if not status:
        return jsonify({"error": "Missing 'status' in request body"}), 400
    
    result = run_command(["status", str(app_id), status])
    return jsonify(result), 200 if result["success"] else 400

@app.route("/followups", methods=["GET"])
def list_followups():
    """List follow-ups. Optional query param: all=true to include future/done items."""
    argv = ["followups"]
    if request.args.get("all") == "true":
        argv.append("--all")
    
    result = run_command(argv)
    return jsonify(result), 200 if result["success"] else 400

@app.route("/followups/<int:followup_id>/done", methods=["POST"])
def mark_followup_done(followup_id):
    """Mark a follow-up as complete."""
    result = run_command(["done", str(followup_id)])
    return jsonify(result), 200 if result["success"] else 400

@app.route("/ics", methods=["GET"])
def export_ics():
    """Export follow-ups as .ics file. Optional query param: app_id=<id> to limit to one app."""
    argv = ["ics"]
    app_id = request.args.get("app_id")
    if app_id:
        argv.append(app_id)
    
    result = run_command(argv)
    return jsonify(result), 200 if result["success"] else 400

@app.route("/export", methods=["GET"])
def export_tracker():
    """Export tracker as JSON."""
    result = run_command(["export"])
    return jsonify(result), 200 if result["success"] else 400

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=False)

