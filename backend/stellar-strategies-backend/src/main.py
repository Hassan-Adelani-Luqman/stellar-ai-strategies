import logging
import os
import sys

# Make `src` importable both as `python src/main.py` and when Vercel loads this file.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

from src.routes.api import api_bp

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = Flask(__name__)
app.json.sort_keys = False
# Public path: vercel.json routes /api/ai/* to this service, keeping the prefix.
app.register_blueprint(api_bp, url_prefix="/api/ai")


@app.errorhandler(HTTPException)
def handle_http_error(error):
    return jsonify({"error": error.name, "message": error.description}), error.code


@app.errorhandler(Exception)
def handle_unexpected_error(error):
    app.logger.exception("Unhandled error")
    return jsonify({"error": "Internal Server Error", "message": "Something went wrong on our side."}), 500


if __name__ == "__main__":
    # Local development only. Set FLASK_DEBUG=1 for the reloader and debugger.
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=os.environ.get("FLASK_DEBUG") == "1")
