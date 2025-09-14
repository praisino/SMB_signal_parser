import os

# Absolute path to the project's root directory
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

class Config:
    # Secure key for session management
    SECRET_KEY = os.environ.get('SECRET_KEY', 'my_secret_key')  # Change this in production
    
    # API Base URL for the backend service
    API_BASE_URL = os.environ.get('API_BASE_URL', 'http://52.56.168.219:8000')
    
    # Database URI for SQLite, which will store the database file in the project directory
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{os.path.join(BASE_DIR, 'app.db')}"
    
    # Disable the modification tracking feature to avoid overhead
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Disable the check_same_thread feature for SQLite
    SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"check_same_thread": False}}

# save api key
SQLITE_CLOUD_API_KEY = "4drjqfYqvBWixlYj0VF7GBfl52V2CYgQ3sxYElUmuTc"
    
