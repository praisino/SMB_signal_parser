from flask import render_template, request, session, redirect, url_for, flash
import MetaTrader5 as mt5
from . import mt5_bp

@mt5_bp.route('/link', methods=['GET', 'POST'])
def link_mt5():
    if 'user' not in session:
        return redirect(url_for('auth.login'))
    
    if request.method == 'POST':
        login = request.form.get('login')
        password = request.form.get('password')
        server = request.form.get('server')

        # Ensure all fields are provided
        if not (login and password and server):
            flash('All fields are required', 'error')
            return redirect(url_for('mt5.link_mt5'))

        # Attempt to initialize MT5 connection
        if mt5.initialize(login=login, password=password, server=server):
            account_info = mt5.account_info()._asdict()
            if account_info:
                return render_template('mt5/account_info.html', info=account_info)
            else:
                flash('Unable to retrieve account info', 'error')
        else:
            flash('Failed to connect to MT5. Check credentials and server.', 'error')

        mt5.shutdown()  # Always shut down the MT5 connection after use

    return render_template('mt5/link_mt5.html')

@mt5_bp.route('/account_info')
def account_info():
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    # Reinitialize MT5 to get updated info (optional for production)
    if mt5.initialize():
        info = mt5.account_info()._asdict()
        mt5.shutdown()  # Ensure shutdown after use
        if info:
            return render_template('mt5/account_info.html', info=info)

    flash('Failed to retrieve account info.', 'error')
    return redirect(url_for('mt5.link_mt5'))

