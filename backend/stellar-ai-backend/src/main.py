import os
import re
import sys
# DON'T CHANGE THIS !!!
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from flask import Flask, send_from_directory
from flask_cors import CORS
from src.models.user import db
from src.routes.user import user_bp
from src.routes.ai_strategies_simple import ai_strategies_bp

app = Flask(__name__, static_folder=os.path.join(os.path.dirname(__file__), 'static'))
app.config['SECRET_KEY'] = 'asdf#FGSgvasgf$5$WGT'

# Enable CORS for all routes
CORS(app)

app.register_blueprint(user_bp, url_prefix='/api')
app.register_blueprint(ai_strategies_bp, url_prefix='/api/ai')

BUNDLED_SQLITE_PATH = os.path.join(os.path.dirname(__file__), 'database', 'app.db')


def database_uri():
    """Choose the database for this environment.

    1. DATABASE_URL / POSTGRES_URL (e.g. Neon or Supabase connected through the
       Vercel Marketplace): shared and persistent. Needed on Vercel so collected
       snapshots and the trained model are visible to every function instance.
    2. On Vercel without one, or any read-only filesystem: an empty SQLite
       database in /tmp, the only writable directory. It works, but each
       instance has its own copy that is lost when the instance recycles.
       It is not seeded from the bundled app.db, which holds local test users.
    3. Otherwise (local development): the bundled SQLite file.
    """
    url = os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL')
    if url:
        # Providers hand out postgres:// URLs; SQLAlchemy needs the driver named.
        return re.sub(r'^postgres(ql)?://', 'postgresql+psycopg://', url)

    if os.environ.get('VERCEL') or not os.access(os.path.dirname(BUNDLED_SQLITE_PATH), os.W_OK):
        tmp_path = '/tmp/app.db'
        app.logger.warning(
            'DATABASE_URL is not set: using per-instance SQLite at %s. Collected '
            'snapshots and training state will not be shared between instances.',
            tmp_path,
        )
        return f'sqlite:///{tmp_path}'

    return f'sqlite:///{BUNDLED_SQLITE_PATH}'


app.config['SQLALCHEMY_DATABASE_URI'] = database_uri()
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
# Serverless instances can sit idle long enough for the server to drop connections.
app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {'pool_pre_ping': True, 'pool_recycle': 300}
if app.config['SQLALCHEMY_DATABASE_URI'].startswith('postgresql'):
    # Transaction-mode connection poolers (e.g. Supabase's) don't support
    # server-side prepared statements, which psycopg uses by default.
    app.config['SQLALCHEMY_ENGINE_OPTIONS']['connect_args'] = {'prepare_threshold': None}
db.init_app(app)
with app.app_context():
    db.create_all()

@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    static_folder_path = app.static_folder
    if static_folder_path is None:
            return "Static folder not configured", 404

    if path != "" and os.path.exists(os.path.join(static_folder_path, path)):
        return send_from_directory(static_folder_path, path)
    else:
        index_path = os.path.join(static_folder_path, 'index.html')
        if os.path.exists(index_path):
            return send_from_directory(static_folder_path, 'index.html')
        else:
            return "index.html not found", 404


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
