from flask import Blueprint


general_bp = Blueprint('general', __name__, template_folder='templates')


# Import routes at the end to avoid circular import issues
from . import general  # Ensure mt5.py contains routes that register with mt5_bp
