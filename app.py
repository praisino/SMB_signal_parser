from flask import Flask 
from flask_cors import CORS
from flask_sqlalchemy import SQLAlchemy
from config import Config
from auth import auth_bp
from general import general_bp
# from mt5 import mt5_bp
from models import db
from socketio_utils import socketio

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

        db.create_all()  # Create tables based on the models
    # Run the app in debug mode
    socketio.run(app, debug=True)