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
    signals_parsed = db.Column(db.Integer, default=0)
    total_trades = db.Column(db.Integer, default=0)
    sl_mgmt_default = db.Column(db.Integer, default=0)
    sl_mgmt_basic = db.Column(db.Integer, default=0)
    sl_mgmt_adv = db.Column(db.Integer, default=0)
    referral_id = db.Column(db.String(50), unique=True)
    referral_count = db.Column(db.Integer, default=0)
    referral_earnings = db.Column(db.Float, default=0.0)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
        return self.password_hash

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
        
    def generate_referral_id(self):
        if not self.referral_id:
            # Generate referral ID: first3lastlettercountry_username_id
            country_code = self.country[:3].lower()
            self.referral_id = f"{country_code}_{self.username}_{self.id}"
        return self.referral_id


# New model for storing group orders
class GroupOrder(db.Model):
    __tablename__ = 'group_orders'
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.String(80), nullable=False)
    order_data = db.Column(db.Text, nullable=False)  # Store JSON string or serialized data
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.now())


class Transaction(db.Model):
    __tablename__ = 'transactions'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), nullable=False)  # 'pending', 'completed', 'failed'
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.now())
    reference = db.Column(db.String(100), unique=True)


class Feedback(db.Model):
    __tablename__ = 'feedback'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=db.func.now())


# This function will be used to create the database tables if they don't exist
def init_db():
    db.create_all()


