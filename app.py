import sys
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Guard: SQLAlchemy currently is incompatible with Python 3.13 in this project.
# Check Python version early and show a clear message instead of the long
# SQLAlchemy traceback seen when running under Python 3.13.
if sys.version_info >= (3, 13):
    sys.stderr.write(
        "ERROR: This project is not compatible with Python 3.13 due to SQLAlchemy/typing issues.\n"
    )
    sys.stderr.write(
        "Please run this project with Python 3.12 or 3.11. See README_PYTHON.md for quick setup instructions.\n"
    )
    sys.exit(1)

from flask import Flask
from flask_cors import CORS
from config import Config
from auth import auth_bp
from general import general_bp
# from mt5 import mt5_bp
from models import db
from socketio_utils import socketio
from flask_migrate import Migrate

def create_app():
    # Create the Flask app instance
    app = Flask(__name__)
    
    # Load the configuration from config.py
    app.config.from_object(Config)
    app.config['WTF_CSRF_ENABLED'] = False
    app.config['SECRET_KEY'] = 'secret!'

    CORS(app, resources={r"/*": {"origins": "*"}})
   

    # Initialize the db with the app
    db.init_app(app)
    Migrate(app, db)
    socketio.init_app(app)

    # Register blueprints for the different components of the app
    app.register_blueprint(auth_bp)
    app.register_blueprint(general_bp)
    # app.register_blueprint(mt5_bp)

    return app

# Initialize the app
app = create_app()

if __name__ == '__main__':
    with app.app_context():
        try:
            db.create_all()
        except Exception as e:
            app.logger.error(f"Error initializing database: {e}")


    # Run the app without the Werkzeug reloader for stable background threads
    # When running directly, use regular Flask server
    # For PyWebView, use webview_launcher.py instead
    app.run(debug=False)