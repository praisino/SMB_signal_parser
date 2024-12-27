from flask import Blueprint

mt5_bp = Blueprint('mt5', __name__, template_folder='templates')

# Import routes at the end to avoid circular import issues
from . import mt5  # Ensure mt5.py contains routes that register with mt5_bp
