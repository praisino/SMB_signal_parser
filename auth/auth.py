from flask import current_app
from flask import render_template, request, redirect, url_for, session, flash
from . import auth_bp
from models import db, User
from datetime import datetime


@auth_bp.route('/')
def index():
    """
    Renders the home page.
    """
    return render_template('auth/index.html', title="Home")


# Signup route
@auth_bp.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        date_of_birth = request.form['date_of_birth']
        country = request.form['country']
        agree_terms = 'agree_terms' in request.form
        consent_reach = 'consent_reach' in request.form
        password = request.form['password']

        # Validate terms agreement
        if not agree_terms:
            flash('You must agree to the Terms and Conditions.')
            return redirect(url_for('auth.signup'))

        # Check if the user or email already exists
        existing_user = User.query.filter_by(username=username).first()
        existing_email = User.query.filter_by(email=email).first()
        if existing_user or existing_email:
            flash('Username or email already exists!')
            return redirect(url_for('auth.signup'))

        # Create a new user
        new_user = User(
            username=username,
            email=email,
            date_of_birth=datetime.strptime(date_of_birth, '%Y-%m-%d'),
            country=country,
            agree_terms=agree_terms,
            consent_reach=consent_reach
        )
        new_user.set_password(password)

        db.session.add(new_user)
        db.session.commit()

        flash('Account created successfully. Please log in.')
        return redirect(url_for('auth.login'))

    return render_template('auth/signup.html')

# Login route
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Retrieve the user by username
        user = User.query.filter_by(username=username).first()
        
        # Check if the user exists and the password is correct
        if user and user.check_password(password):
            session['user'] = username
            flash('Login successful!', 'success')
            return redirect(url_for('general.link_account'))
        
        # Invalid credentials
        flash('Invalid credentials, please try again.', 'danger')
    
    return render_template('auth/login.html')

# Logout route
@auth_bp.route('/logout')
def logout():
    # Remove the user from the session and redirect to login
    session.pop('user', None)
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))
