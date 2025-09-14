from flask import current_app
from flask import render_template, request, redirect, url_for, session, flash, jsonify
from . import auth_bp
import requests
from datetime import datetime

# Backend API URL
BACKEND_URL = "http://52.56.168.219:8000"  # Production backend URL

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
        source = request.form.get('source', '')
        referral = request.form.get('referral_id', '') if source == 'referral' else source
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
                "referral": referral if referral else None,
            }

            # Send registration request to backend using configured API base URL
            response = requests.post(
                f"{current_app.config['API_BASE_URL']}/register", 
                json=user_data,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code == 200:
                # Also create user in local database
                from models import User, db
                local_user = User(
                    username=username,
                    email=email,
                    date_of_birth=dob,
                    country=country,
                    agree_terms=agree_terms,
                    consent_reach=consent_reach
                )
                local_user.set_password(password)
                db.session.add(local_user)
                try:
                    db.session.commit()
                except Exception as e:
                    current_app.logger.error(f"Failed to create local user: {str(e)}")
                    db.session.rollback()
                    # Continue anyway since the backend registration was successful
                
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
            # Send login request to backend using configured API base URL
            response = requests.post(
                f"{current_app.config['API_BASE_URL']}/login", 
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
                session['referral_id'] = auth_data.get('referral_id')
                session['referral_count'] = auth_data.get('referral_count', 0)
                session['referral_earnings'] = auth_data.get('referral_earnings', 0)
                session['days_remaining'] = auth_data.get('days_remaining', 0)

                # Update or create local user
                from models import User, db
                from datetime import datetime
                local_user = User.query.filter_by(username=username).first()
                
                # If user doesn't exist locally, create it
                if not local_user:
                    local_user = User(
                        username=username,
                        email=auth_data.get('email', ''),  # You might need to fetch this from the backend
                        date_of_birth=datetime.now(),  # You might need to fetch this from the backend
                        country='',  # You might need to fetch this from the backend
                        agree_terms=True,
                        consent_reach=True
                    )
                    db.session.add(local_user)

                # Update user's plan and expiry
                local_user.plan = auth_data.get('plan')
                try:
                    local_user.expiry = datetime.strptime(auth_data.get('expiry', ''), '%Y-%m-%dT%H:%M:%S')
                except (ValueError, TypeError):
                    current_app.logger.error(f"Failed to parse expiry date: {auth_data.get('expiry')}")
                
                try:
                    db.session.commit()
                except Exception as e:
                    current_app.logger.error(f"Failed to update local user: {str(e)}")
                    db.session.rollback()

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
