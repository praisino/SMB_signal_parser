from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

# Initialize the SQLAlchemy instance
db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    date_of_birth = db.Column(db.Date, nullable=False)
    country = db.Column(db.String(80), nullable=False)
    agree_terms = db.Column(db.Boolean, nullable=False, default=False)
    consent_reach = db.Column(db.Boolean, nullable=False, default=False)
    password_hash = db.Column(db.String(128), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.now())
    plan = db.Column(db.String(50), nullable=True)
    expiry = db.Column(db.DateTime, nullable=True)
    

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        return self.password_hash

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


# New model for storing group orders
class GroupOrder(db.Model):
    __tablename__ = 'group_orders'
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.String(80), nullable=False)
    order_data = db.Column(db.Text, nullable=False)  # Store JSON string or serialized data
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.now())


# This function will be used to create the database tables if they don't exist
def init_db():
    db.create_all()


