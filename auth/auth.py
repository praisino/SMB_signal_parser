from flask import current_app
from flask import render_template, request, redirect, url_for, session, flash, jsonify
from . import auth_bp
import requests
from datetime import datetime

# Backend API URL
BACKEND_URL = "http://52.56.168.219:8000"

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

        try:
            # Convert date string to datetime object and then format it
            dob = datetime.strptime(date_of_birth, '%Y-%m-%d')
            formatted_dob = dob.strftime('%Y-%m-%d')

            # Prepare the data for the backend API
            user_data = {
                "username": username,
                "email": email,
                "password": password,
                "date_of_birth": formatted_dob,
                "country": country,
            }

            # Send registration request to backend
            response = requests.post(
                f"{BACKEND_URL}/register", 
                json=user_data,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                flash('Account created successfully. Please log in.')
                return redirect(url_for('auth.login'))
            else:
                error_detail = response.json().get('detail', 'Registration failed')
                flash(f"Registration failed: {error_detail}")
                current_app.logger.error(f"Registration failed: {response.text}")
                return redirect(url_for('auth.signup'))
                
        except requests.RequestException as e:
            current_app.logger.error(f"Registration request failed: {str(e)}")
            flash('Registration failed. Please try again later.')
            return redirect(url_for('auth.signup'))
        except Exception as e:
            current_app.logger.error(f"Unexpected error during registration: {str(e)}")
            flash('An unexpected error occurred. Please try again.')
            return redirect(url_for('auth.signup'))

    return render_template('auth/signup.html')

# Login route
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        # Prepare login data
        login_data = {
            "username": username,
            "password": password
        }
        
        try:
            # Send login request to backend
            response = requests.post(
                f"{BACKEND_URL}/login", 
                data={"username": username, "password": password},
                headers={
                    "Content-Type": "application/x-www-form-urlencoded"
                }
            )
            
            if response.status_code == 200:
                auth_data = response.json()
                # view auth_data
                current_app.logger.info(f"Authentication successful for user: {username}")
                current_app.logger.debug(f"Auth data: {auth_data}")
                # Store the token and user info in session
                session['access_token'] = auth_data['access_token']
                session['user'] = username
                session['is_active'] = auth_data['is_active']
                session['subscription_required'] = auth_data['subscription_required']
                session['plan'] = auth_data['plan']
                session['expiry'] = auth_data['expiry']

                # if session plan is not == PLN_vuoxw1pugggfn6q and subscription_required is True redirect to https://paystack.shop/pay/hm17l603wi
                if session['plan'] != 'PLN_vuoxw1pugggfn6q' and session['subscription_required']:
                    current_app.logger.info(f"User {username} requires subscription. Will redirect to payment page.")
                    return render_template(
                        'auth/redirect.html',
                        message='Login successful! You will be redirected to the subscription page because no active subscription was found.',
                        redirect_url="https://paystack.shop/pay/hm17l603wi"
                    )

                # Flash success message
                current_app.logger.info(f"User {username} logged in successfully. Session info: {session}")
                flash('Login successful!', 'success')
                return redirect(url_for('general.trade_profile'))
            else:
                error_detail = response.json().get('detail', 'Login failed')
                flash(error_detail, 'danger')
                return redirect(url_for('auth.login'))
                
        except requests.RequestException as e:
            flash('Login failed. Please try again later.', 'danger')
            return redirect(url_for('auth.login'))
    
    return render_template('auth/login.html')

# Logout route
@auth_bp.route('/logout')
def logout():
    # Clear all session data
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('auth.login'))
