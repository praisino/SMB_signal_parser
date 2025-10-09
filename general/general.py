from flask import render_template, session, redirect, url_for, request, jsonify, flash, copy_current_request_context, current_app
import logging
logging.basicConfig(level=logging.INFO)
from datetime import datetime, timedelta
import requests
import json
import pytz
from general import general_bp
from models import db, User, Transaction, Feedback
from general.utils import initialize_mt5, get_account_details, fetch_open_trades, fetch_pending_orders, place_trade, modify_order, add_group_order, get_group_order, get_group_order_count, manage_live_trades
from general.signal_parser import parse_signal_with_llm, clean_signals
from general.ocr_utils import extract_text_from_image
import logging
import MetaTrader5 as mt5
import traceback

from threading import Thread, Lock, Event
import time
from socketio_utils import socketio
import os
import subprocess
import winreg
from flask import current_app

logging.basicConfig(level=logging.DEBUG)
POLL_INTERVAL_SECONDS = 5

# Ensure we only start one account_info thread per-app
_account_info_thread_started_key = 'ACCOUNT_INFO_THREAD_STARTED'

# Shared cache for market prices (updated by fetch_market_price threads)
MARKET_PRICE_CACHE = {}
MARKET_PRICE_LOCK = Lock()
# Event to signal market price update
MARKET_PRICE_UPDATE_EVENT = Event()
# Per-symbol subscriber count
MARKET_PRICE_SUBSCRIBERS = {}
MARKET_PRICE_SUBSCRIBERS_LOCK = Lock()

def get_mt5_install_path():
    # Try common install locations first (faster)
    possible_paths = [
        os.path.expandvars(r"%APPDATA%\MetaTrader 5"),
        r"C:\Program Files\MetaTrader 5",
        r"C:\Program Files (x86)\MetaTrader 5"
    ]
    for p in possible_paths:
        if os.path.exists(p):
            return p
    # Fallback to registry search if not found above
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\MetaQuotes\MetaTrader 5") as key:
            path, _ = winreg.QueryValueEx(key, "InstallPath")
            if os.path.exists(path):
                return path
    except Exception:
        pass
    return None

@general_bp.route('/user_profile', methods=['GET', 'POST'])
def user_profile():
    current_app.logger.info("Accessing user_profile route")
    
    if 'user' not in session:
        current_app.logger.warning("No user in session, redirecting to login")
        return redirect(url_for('auth.login'))

    # Get local user for database operations
    user = User.query.filter_by(username=session['user']).first()
    current_app.logger.info(f"Found user in database: {user is not None}")
    if not user:
        flash("User not found in local database.", "error")
        return redirect(url_for('auth.login'))
        
    # Get user data from session and local user
    user_data = {
        'username': session['user'],
        'email': user.email if user and hasattr(user, 'email') else None,
        'referral_id': session.get('referral_id'),
        'referral_count': session.get('referral_count', 0),
        'referral_earnings': float(session.get('referral_count', 0)),  # Ensure this is a float
        'expiry': session.get('expiry'),
        'plan': session.get('plan'),
        'signals_parsed': session.get('signals_parsed', 0),
        'is_active': session.get('is_active', False),
        'created_at': user.created_at if user and hasattr(user, 'created_at') else datetime.now(),
        'date_of_birth': user.date_of_birth if user and hasattr(user, 'date_of_birth') else None,
        'country': user.country if user and hasattr(user, 'country') else None
    }

    if request.method == 'POST':
        # Handle feedback submission
        feedback_content = request.form.get('feedback')
        if feedback_content:
            feedback = Feedback(
                user_id=user.id,
                content=feedback_content
            )
            db.session.add(feedback)
            db.session.commit()
            flash("Thank you for your feedback!", "success")

        # Handle withdrawal request
        if 'withdraw' in request.form and user_data.get('referral_earnings', 0) > 0:
            try:
                # Call the backend API to create withdrawal
                response = requests.post(
                    f"{current_app.config['API_BASE_URL']}/withdrawals",
                    headers={"Authorization": f"Bearer {session.get('access_token')}"},
                    json={
                        "amount": user_data['referral_earnings'],
                        "method": "Tremendous",  # Default method
                        "note": "Referral earnings withdrawal"
                    }
                )
                if response.status_code == 200:
                    # Successfully created withdrawal
                    withdrawal_data = response.json()
                    flash(f"Withdrawal request submitted successfully! Reference: {withdrawal_data['tx_id']}", "success")
                    # Update session data
                    session['referral_earnings'] = 0  # Reset earnings after withdrawal
                else:
                    error_data = response.json()
                    flash(f"Withdrawal request failed: {error_data.get('detail', 'Unknown error')}", "error")
            except Exception as e:
                flash(f"Error processing withdrawal: {str(e)}", "error")

    # Get withdrawal stats and history from backend API
    withdrawal_stats = {'reserved': 0, 'disbursed': 0, 'available': 0}
    transactions = []
    
    try:
        # Log access token
        access_token = session.get('access_token')
        current_app.logger.info(f"Using access token: {access_token[:10]}..." if access_token else "No access token found")

        api_base_url = current_app.config['API_BASE_URL']
        current_app.logger.info(f"Using API base URL: {api_base_url}")

        try:
            # Get withdrawal stats
            current_app.logger.info("Attempting to get withdrawal stats...")
            stats_response = requests.get(
                f"{api_base_url}/withdrawals/stats",
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/json"
                }
            )
            current_app.logger.info(f"Stats response status: {stats_response.status_code}")
            current_app.logger.info(f"Stats response headers: {stats_response.headers}")
            current_app.logger.info(f"Stats response raw text: {stats_response.text}")
            
            if stats_response.status_code == 200:
                withdrawal_stats = stats_response.json()
                current_app.logger.info(f"Withdrawal stats: {withdrawal_stats}")
            else:
                current_app.logger.error(f"Stats response error: {stats_response.text}")
                current_app.logger.error(f"Stats response status code: {stats_response.status_code}")
                current_app.logger.error(f"Stats response headers: {stats_response.headers}")
        except requests.exceptions.RequestException as e:
            current_app.logger.error(f"Request exception during stats fetch: {str(e)}", exc_info=True)
        
        try:
            # Get recent transactions
            current_app.logger.info("Attempting to get withdrawal history...")
            history_response = requests.get(
                f"{api_base_url}/withdrawals",  # Will get all withdrawals for the authenticated user
                headers={
                    "Authorization": f"Bearer {access_token}",
                    "Accept": "application/json",
                }
            )
            current_app.logger.info(f"History response status: {history_response.status_code}")
            current_app.logger.info(f"History response headers: {history_response.headers}")
            current_app.logger.info(f"History response raw text: {history_response.text}")

            if history_response.status_code == 200:
                transactions = history_response.json()
                # Convert string timestamps to datetime objects
                for tx in transactions:
                    tx['created_at'] = datetime.strptime(tx['created_at'], '%Y-%m-%dT%H:%M:%S')
                current_app.logger.info(f"Found {len(transactions)} transactions")
            else:
                current_app.logger.error(f"History response error: {history_response.text}")
                current_app.logger.error(f"History response status code: {history_response.status_code}")
                current_app.logger.error(f"History response headers: {history_response.headers}")
        except requests.exceptions.RequestException as e:
            current_app.logger.error(f"Request exception during history fetch: {str(e)}", exc_info=True)
    except Exception as e:
        current_app.logger.error(f"Error fetching withdrawal information: {str(e)}", exc_info=True)
        flash(f"Error fetching withdrawal information: {str(e)}", "error")

    # Get trading statistics from group orders
    from general.utils import get_group_orders

    group_orders = get_group_orders()
    total_trades = sum(order['no_of_trades'] for order in group_orders.values() if isinstance(order, dict))
    
    sl_management_counts = {'default': 0, 'break_even_basic': 0, 'break_even_adv': 0}
    for order in group_orders.values():
        if isinstance(order, dict):
            stop_losses = order.get('stop_losses', [])
            entry_price = order.get('entry_price')
            if len(stop_losses) == 1:  # Default
                sl_management_counts['default'] += 1
            elif all(sl == entry_price for sl in stop_losses):  # Break Even Basic
                sl_management_counts['break_even_basic'] += 1
            elif any(sl != entry_price and sl != order.get('stop_loss') for sl in stop_losses):  # Break Even Advanced
                sl_management_counts['break_even_adv'] += 1

    user_stats = {
        'signals_parsed': len(group_orders),
        'total_trades': total_trades,
        'sl_mgmt': {
            'default': sl_management_counts['default'],
            'break_even_basic': sl_management_counts['break_even_basic'],
            'break_even_adv': sl_management_counts['break_even_adv']
        }
    }

    next_subscription = user_data.get('expiry', 'No active subscription')
    if next_subscription and next_subscription != 'No active subscription':
        try:
            # Try to parse and format the expiry date
            expiry_date = datetime.strptime(next_subscription, '%Y-%m-%dT%H:%M:%S')
            next_subscription = expiry_date.strftime('%Y-%m-%d')
        except (ValueError, TypeError):
            next_subscription = 'No active subscription'

    return render_template('general/user_profile.html',
                         user=user_data,
                         stats=user_stats,
                         next_subscription_date=next_subscription,
                         referral={'id': user_data.get('referral_id', ''),
                                 'subscribed_count': user_data.get('referral_count', 0),
                                 'reward': user_data.get('referral_earnings', 0),
                                 'transactions': transactions,
                                 'withdrawal_stats': withdrawal_stats})


@general_bp.route('/trade_profile')
def trade_profile():
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    username = session['user'].capitalize()
    user_timezone = session.get('timezone', 'UTC')
    current_time = datetime.now(pytz.timezone(user_timezone))

    try:
        # Get account details
        account_details = get_account_details()
        
        # Get initial trade history (will be updated by websocket)
        trade_history = fetch_trade_history(10)  # Get last 10 trades for initial display
        
    except Exception as e:
        flash(f"Error retrieving account information: {e}", "danger")
        account_details = []
        trade_history = []

    return render_template(
        'general/trade_profile.html',
        username=username,
        current_time=current_time,
        account_details=account_details,
        timezone=user_timezone,
        trade_history=trade_history,  # Pass initial trade history
    )


def account_info(app):
    with app.app_context():
        last_data = {
            'account_details': None,
            'open_trades': None,
            'pending_orders': None,
            'trade_history': None,
            'market_prices': {}
        }
        import time
        while True:
            try:
                new_data = {}
                # Get account details
                try:
                    new_data['account_details'] = get_account_details()
                    # logging.debug("Got account details")
                except Exception as e:
                    logging.info(f"Failed to get account details: {e}")
                    new_data['account_details'] = None

                # Get open trades
                try:
                    new_data['open_trades'] = fetch_open_trades()
                    # logging.debug(f"Got {len(new_data['open_trades'] or [])} open trades")
                except Exception as e:
                    logging.debug(f"No open trades available: {e}")
                    new_data['open_trades'] = None

                # Get pending orders
                try:
                    new_data['pending_orders'] = fetch_pending_orders()
                    # logging.debug(f"Got {len(new_data['pending_orders'] or [])} pending orders")
                except Exception as e:
                    logging.debug(f"No pending orders available: {e}")
                    new_data['pending_orders'] = None

                # Get trade history - increase to 10 trades
                try:
                    new_data['trade_history'] = fetch_trade_history(10)
                    history_count = len(new_data['trade_history'] or [])
                    # logging.debug(f"Got {history_count} historical trades")
                    if history_count == 0:
                        logging.debug("No trade history found")
                except Exception as e:
                    logging.error(f"Error fetching trade history: {e}")
                    logging.error(traceback.format_exc())
                    new_data['trade_history'] = None

                # Get market prices
                try:
                    with MARKET_PRICE_LOCK:
                        new_data['market_prices'] = dict(MARKET_PRICE_CACHE)
                except Exception as e:
                    logging.debug(f"Failed to collect market prices: {e}")
                    new_data['market_prices'] = None

                # Apply SL manager
                try:
                    from general.sl_manager import check_and_update_group_sl
                    check_and_update_group_sl(new_data['open_trades'])
                except Exception as e:
                    logging.info(f"SL manager not applied: {e}")

                # # Log data before emission
                # try:
                #     mp_count = len(new_data.get('market_prices', {}) or {})
                #     logging.debug(f"Emitting data - Keys: {list(new_data.keys())}, History: {bool(new_data.get('trade_history'))}")
                # except Exception:
                #     pass

                # Only emit if we have some valid data
                if any(v is not None for v in new_data.values()):
                    socketio.emit('account_info', new_data, namespace='/account_info')
                    
                    # Update last_data for changed values
                    for k, v in new_data.items():
                        if v is not None:
                            last_data[k] = v

                time.sleep(1)  # Poll every second
            except Exception as e:
                logging.error(f"Error in account_info thread: {e}")
                logging.error(traceback.format_exc())

@socketio.on('connect', namespace='/account_info')
def on_connect():
    from flask import current_app
    logging.info("Client connected to account_info namespace")
    app = current_app._get_current_object()
    # Ensure we only start one background thread per app instance
    if not app.config.get(_account_info_thread_started_key):
        app.config[_account_info_thread_started_key] = True
        Thread(target=account_info, args=(app,), daemon=True).start()
    else:
        logging.debug("account_info thread already running; not starting another.")


def fetch_market_price(symbol):
    """Fetch market price and update shared cache for the given symbol only."""
    from . import utils
    import time

    if not mt5.initialize():
        utils.initialize_mt5()
    if not mt5.symbol_select(symbol, True):
        logging.error(f"Failed to enable symbol {symbol}")
        return

    while True:
        try:
            tick = mt5.symbol_info_tick(symbol)
            if tick:
                try:
                    symbol_info = mt5.symbol_info(symbol)
                    spread = getattr(symbol_info, 'spread', None)
                except Exception:
                    spread = None
                with MARKET_PRICE_LOCK:
                    MARKET_PRICE_CACHE[symbol] = {
                        'symbol': symbol,
                        'bid': float(tick.bid),
                        'ask': float(tick.ask),
                        'spread': spread,
                        'ts': time.time()
                    }
                # logging.debug(f"MARKET_PRICE_CACHE updated for {symbol}")
        except Exception as e:
            logging.error(f"Error fetching price: {e}")
            if not mt5.initialize():
                utils.initialize_mt5()





@general_bp.route('/account_trade/<int:account_id>', methods=["GET", "POST"])
def account_trade(account_id):
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    user = User.query.filter_by(username=session['user']).first()
    if not user:
        flash("User not found", "error")
        return redirect(url_for('auth.login'))

    try:
        logging.info(f"Accessing /account_trade with account_id: {account_id}")
        logging.info("Fetching account info...")
        account_info = get_account_details()
        logging.info(f"Account info retrieved: {account_info}")

        logging.info("Fetching trades...")
        trades = fetch_open_trades()
        logging.info(f"Trades retrieved: {trades}")
    except Exception as e:
        flash(f"Error accessing account or trades: {e}", "danger")
        return render_template('general/account_trade.html', account_id=account_id, account_info=None, trades=None)    # Handle form submission for trading signals
    if request.method == "POST":
        input_type = request.form.get("input_type", "text")
        signal_text = ""

        if input_type == "text":
            signal_text = request.form.get("signal", "").strip()
        elif input_type == "image":
            image_file = request.files.get("signal_image")
            if image_file and image_file.filename:
                try:
                    signal_text = extract_text_from_image(image_file).strip()
                    logging.info(f"OCR extracted text: {signal_text}")
                except Exception as e:
                    logging.error(f"OCR extraction failed: {e}")
                    flash("Failed to extract text from image. Please try again.", "danger")
                    return render_template('general/account_trade.html', account_id=account_id, account_info=account_info, trades=trades)
            else:
                flash("No image uploaded.", "danger")
                return render_template('general/account_trade.html', account_id=account_id, account_info=account_info, trades=trades)

        logging.info(f"Received signal text: '{signal_text}'")

        if not signal_text:
            flash("Signal text is required.", "danger")
        else:
            try:
                logging.info("Parsing signal...")
                parsed_data = parse_signal_with_llm(clean_signals(signal_text), user)

                # Log the parsed data
                logging.info(f"Parsed data: {parsed_data}") 

                # If there's a warning, flash it
                if parsed_data.get("warning"):
                    flash(parsed_data["warning"], "warning")

                # Render the confirmation page with parsed data
                return render_template(
                    'general/confirm_signal.html',
                    account_id=account_id,
                    parsed_data=parsed_data,
                    default_lot_size=request.form.get("default_lot_size", 0.01),
                    number_of_trades=request.form.get("number_of_trades", 1),
                    sl_management="sl_management" in request.form,
                )
            except ValueError as e:
                logging.error(f"Error parsing signal: {e}")
                flash(f"Signal parsing error: {e}", "danger")

    # Render the account_trade page for GET requests or after errors
    return render_template(
        'general/account_trade.html',
        account_id=account_id,
        account_info=account_info,
        trades=trades,
    )


@general_bp.route('/confirm_signal', methods=["POST"])
def confirm_signal():
    try:
        # Initialize MT5
        initialize_mt5()

        # Get current user
        user = User.query.filter_by(username=session['user']).first()
        if not user:
            flash("User not found", "error")
            return redirect(url_for('auth.login'))
        
        # Parse form data
        account_id = int(request.form.get("account_id"))
        symbol = request.form.get("symbol")
        order_type = request.form.get("order_type")
        entry_price = float(request.form.get("entry_price"))
        stop_loss = float(request.form.get("stop_loss"))
        take_profits = request.form.getlist("take_profits[]")
        take_profits = [float(tp) for tp in take_profits if tp]
        lot_size = float(request.form.get("lot_size", 0.01))
        number_of_trades = int(request.form.get("number_of_trades", 1))
        sl_management = request.form.get("sl_management")

        # Print form data for debugging
        print(f"Symbol: {symbol}, Order Type: {order_type}, Entry Price: {entry_price}, Stop Loss: {stop_loss}, Take Profits: {take_profits}, Lot Size: {lot_size}, Number of Trades: {number_of_trades}, SL Management: {sl_management}")

        # Ensure symbol is available and visible
        symbol_info = mt5.symbol_info(symbol)
        if symbol_info is None or not symbol_info.visible:
            if not mt5.symbol_select(symbol, True):
                raise ValueError(f"Symbol {symbol} is not available or cannot be activated.")

        # Get market price
        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            raise ValueError(f"Unable to retrieve market price for {symbol}.")
        market_price = tick.ask
        

        # Only adjust if order_type is a pending order
        pending_types = {"BUY_LIMIT", "SELL_LIMIT", "BUY_STOP", "SELL_STOP"}
        if order_type in pending_types:
            if entry_price > market_price + (market_price * 0.00001):
                order_type = "BUY_STOP" if order_type.startswith("BUY") else "SELL_LIMIT"
            elif entry_price < market_price - (market_price * 0.00001):
                order_type = "BUY_LIMIT" if order_type.startswith("BUY") else "SELL_STOP"



        # Log trade details
        logging.debug(f"Adjusted Order Type: {order_type}, Market Price: {market_price}")
        logging.debug(f"Symbol: {symbol}, Order Type: {order_type}, Entry Price: {entry_price}")
        logging.debug(f"Stop Loss: {stop_loss}, Take Profits: {take_profits}")
        logging.debug(f"Number of trades: {number_of_trades}")
        logging.debug(f"Take Profits: {take_profits}, Type: {type(take_profits)}")

        # Create trade group
        group_id = f"{symbol}_{order_type}_{entry_price}"
        group_data = {
            "group_id": group_id,
            "status": "pending",
            "no_of_trades": 0,
            "symbol": symbol,
            "order_type": order_type,
            "entry_price": entry_price ,
            "lot_size": lot_size,
            "stop_loss": stop_loss,
            "take_profits": take_profits,
            "tickets": []
        }

        # Update group data
        group_data["no_of_trades"] = number_of_trades

        # Update status to "active" if trade symbol is buy or sell
        if order_type in ["BUY", "SELL"]:
            group_data["status"] = "active"
            # Use current market price for active trades
            if tick:
                if order_type == "BUY":
                    group_data["entry_price"] = tick.ask
                elif order_type == "SELL":
                    group_data["entry_price"] = tick.bid
            else:
                logging.error(f"Could not fetch tick data for symbol: {symbol}")
                group_data["entry_price"] = entry_price  # fallback to submitted entry_price
        
        # stop losses should adjust based on sl_management option
        if sl_management == "break_even_advance":
            group_data["stop_losses"] = [group_data['entry_price']] + group_data['take_profits'][:-1]
        elif sl_management == "break_even_basic":
            group_data["stop_losses"] = [group_data['entry_price']]*(group_data['no_of_trades'])
        else:
            group_data["stop_losses"] = [group_data['stop_loss']]*group_data['no_of_trades']

        
        # Place trades
        for i in range(number_of_trades):
            logging.info(f"Placing trade {i + 1} of {number_of_trades}...")     
            tp = take_profits[i] if i < len(take_profits) else take_profits[-1]
            logging.info(f"order_type: {order_type}, lot_size: {lot_size}, stop_loss: {stop_loss}, tp: {tp}, symbol: {symbol}")
            ticket_id = place_trade(symbol, order_type, lot_size, stop_loss, tp, entry_price, user=user, sl_mgmt_type=sl_management)
            group_data["tickets"].append(ticket_id)
            logging.info(f"Ticket ID: {ticket_id}")        
        # Save group data
        logging.info(f"Saving group data: /n {group_data}")
        add_group_order(group_id, group_data)
        
        # Update user stats in cloud database
        try:
            # Get current user stats from backend
            stats_response = requests.get(
                f"{current_app.config['API_BASE_URL']}/user/stats",
                headers={"Authorization": f"Bearer {session.get('access_token')}"}
            )
            current_stats = stats_response.json() if stats_response.status_code == 200 else {
                "total_trades": 0,
                "signals_parsed": 0,
                "sl_mgmt_default": 0,
                "sl_mgmt_basic": 0,
                "sl_mgmt_adv": 0
            }
            
            # Increment the appropriate stats
            current_stats["total_trades"] += number_of_trades
            current_stats["signals_parsed"] += 1
            
            # Increment the appropriate SL management counter
            if sl_management == "break_even_advance":
                current_stats["sl_mgmt_adv"] += 1
            elif sl_management == "break_even_basic":
                current_stats["sl_mgmt_basic"] += 1
            else:  # default
                current_stats["sl_mgmt_default"] += 1
                
            # Send updated stats to backend
            update_response = requests.post(
                f"{current_app.config['API_BASE_URL']}/user/stats/update",
                headers={
                    "Authorization": f"Bearer {session.get('access_token')}",
                    "Content-Type": "application/json"
                },
                json=current_stats
            )
            
            if update_response.status_code != 200:
                logging.error(f"Failed to update user stats: {update_response.text}")
                
        except Exception as e:
            logging.error(f"Error updating user stats: {e}")
            logging.error(traceback.format_exc())


        # Preview group data
        logging.info(f"Group data from db: {get_group_order(group_id)}")
        logging.info(f"Group data count: {get_group_order_count(group_id)}")
        logging.info(f"Group Data: {group_data}")



        flash("Trades placed successfully!", "success")
        return redirect(url_for("general.trade_profile", account_id=account_id))

    except ValueError as e:
        logging.error(f"Value Error: {e}")
        logging.error(f"Error placing trades: {traceback.format_exc()}")
        flash(f"Invalid input: {e}", "danger")
    except Exception as e:
        logging.error(f"Error placing trades: {e}")
        logging.error(f"Error placing trades: {traceback.format_exc()}")
        flash(f"Error executing trades: {e}", "danger")
    finally:
        # Shutdown MT5 session
        mt5.shutdown()

    return redirect(url_for("general.trade_profile", account_id=request.form.get("account_id")))


@general_bp.route('/manage_order/<int:ticket_id>', methods=["GET", "POST"])
def manage_order(ticket_id):
    if request.method == "POST":
        # Handle form submission for trade management
        # (e.g., update stop loss and take profit)
        stop_loss = request.form.get("stop_loss")
        take_profit = request.form.get("take_profit")
        volume = request.form.get("volume")

        # Update stop loss and take profit
        modify_order(ticket_id, SL=stop_loss, TP=take_profit, volume=volume)
        
        flash("Trade updated successfully!", "success")
        return redirect(url_for('general.trade_profile'))
        
    else:
        # Render the trade management page
        order = mt5.orders_get(ticket=ticket_id)
        print("Order: ", order)
        if order is None:
            flash("Trade not found.", "danger")
            return redirect(url_for('general.trade_profile'))
        else:
            return render_template('general/manage_order.html', order=order)

        

# Test route for price updates
@general_bp.route('/test')
def test_page():
    return render_template('general/test.html')

# Handle Close order
@general_bp.route('/close_order/<string:symbol>/<int:ticket_id>', methods=["GET"])
def close_order(symbol, ticket_id):
   # Ensure connection to MetaTrader 5 is active
    if not mt5.initialize():
        print("Failed to initialize MetaTrader 5.")
        return

    # Request the order by ticket ID
    order = mt5.orders_get(ticket=ticket_id)

    if order is None or len(order) == 0:
        print(f"Order with ticket ID {ticket_id} not found.")
        return

    # Check if the order is still pending (status: ORDER_STATE_PENDING)
    if order[0].type == mt5.ORDER_TYPE_BUY_LIMIT or order[0].type == mt5.ORDER_TYPE_SELL_LIMIT or order[0].type == mt5.ORDER_TYPE_BUY_STOP or order[0].type == mt5.ORDER_TYPE_SELL_STOP:
        # Create an order to close the pending trade (by sending a "delete" request for pending order)
        request = {
            "action": mt5.TRADE_ACTION_REMOVE,
            "symbol": symbol,
            "order": ticket_id,
        }

        # Send the request to close the pending order
        result = mt5.order_send(request)

        if result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"Failed to close pending order. Error: {result.comment}")
        else:
            print(f"Pending order with ticket ID {ticket_id} closed successfully.")
    else:
        print("The order is not pending, cannot be closed.")

    return redirect(url_for('general.trade_profile'))


@general_bp.route('/manage_trade/<int:ticket_id>', methods=['GET', 'POST'])
def manage_trade(ticket_id):
    if request.method == "POST":
        stop_loss = request.form.get('stop_loss')
        take_profit = request.form.get('take_profit')
        volume = request.form.get('volume')
        try:
            success = manage_live_trades(ticket_id, stop_loss, take_profit, volume)
            if success:
                flash("Trade updated successfully!", "success")
                # Redirect to trade profile after update
                return redirect(url_for('general.trade_profile'))
            else:
                flash("Failed to update trade.", "danger")
                # Stay on the manage page to allow retry
                return redirect(url_for('general.manage_trade', ticket_id=ticket_id))
        except Exception as e:
            flash(f"Error updating trade: {e}", "danger")
            logging.error(f"Error updating trade: {e}")
            return redirect(url_for('general.manage_trade', ticket_id=ticket_id))
    else:
        trade = mt5.positions_get(ticket=ticket_id)
        if not trade or len(trade) == 0:
            flash("Trade not found.", "danger")
            return redirect(url_for('general.trade_profile'))
        return render_template('general/manage_trade.html', trade=trade)

@general_bp.route('/close_trade', methods=['POST'])
def close_trade():
    ticket_id = int(request.form.get('ticket_id'))
    if not mt5.initialize():
        flash("Failed to initialize MetaTrader 5.", "danger")
        return redirect(url_for('general.user_profile'))
    order = mt5.positions_get(ticket=ticket_id)
    if order and len(order) > 0:
        symbol = order[0].symbol
        volume = order[0].volume
        order_type = order[0].type
        price = mt5.symbol_info_tick(symbol).bid if order_type == mt5.ORDER_TYPE_BUY else mt5.symbol_info_tick(symbol).ask
        close_request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": mt5.ORDER_TYPE_SELL if order_type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY,
            "position": ticket_id,
            "price": price,
            "deviation": 20,
            "magic": 0,
            "comment": "Closed by user"
        }
        result = mt5.order_send(close_request)
        mt5.shutdown()
        if result.retcode == mt5.TRADE_RETCODE_DONE:
            flash("Trade closed successfully!", "success")
        else:
            flash(f"Failed to close trade: {result.comment}", "danger")
    else:
        mt5.shutdown()
        flash("Trade not found.", "danger")
    return redirect(url_for('general.trade_profile'))
def fetch_trade_history(n=50):
    try:
        # Initialize MT5 and verify connection
        if not mt5.initialize():
            logging.error("Failed to initialize MT5")
            raise RuntimeError("MT5 initialization failed") 
            
        # Get history for last 30 days
        from_date = datetime.now() - timedelta(days=30)
        to_date = datetime.now()
        
        # First try to get history deals
        history = mt5.history_deals_get(from_date, to_date)
        if history is None:
            logging.error("Failed to get history deals")
            raise RuntimeError("Error retrieving trade history")
            
        trades = []
        mt5_order_types = {
            str(mt5.ORDER_TYPE_BUY): "BUY", 
            str(mt5.ORDER_TYPE_SELL): "SELL",
            str(mt5.ORDER_TYPE_BUY_LIMIT): "BUY_LIMIT",
            str(mt5.ORDER_TYPE_SELL_LIMIT): "SELL_LIMIT", 
            str(mt5.ORDER_TYPE_BUY_STOP): "BUY_STOP",
            str(mt5.ORDER_TYPE_SELL_STOP): "SELL_STOP"
        }

        if history:
            # Process latest n deals
            for deal in history[-n:]:
                # Only include exit deals (entry=1 means close position)
                if deal.entry == 1:  
                    # Get symbol info for digits precision
                    symbol_info = mt5.symbol_info(deal.symbol)
                    digits = symbol_info.digits if symbol_info else 5
                    
                    # Basic trade info that's always available
                    trade_info = {
                        "id": deal.ticket,
                        "symbol": deal.symbol,
                        "order_type": mt5_order_types.get(str(deal.type), "UNKNOWN"),
                        "volume": deal.volume,
                        "profit": round(deal.profit, 2),
                        "price": round(deal.price, digits),
                        "time": datetime.fromtimestamp(deal.time).strftime('%Y-%m-%d %H:%M:%S'),
                        "comment": deal.comment or ""
                    }

                    # Add these to match template but they aren't available in history
                    trade_info.update({
                        "current_price": None,  # Not applicable for historical deals
                        "stop_loss": None,      # Not available in history
                        "take_profit": None     # Not available in history 
                    })

                    trades.append(trade_info)

        # Return trades in reverse chronological order
        return trades[::-1]

    except Exception as e:
        logging.error(f"Error fetching trade history: {e}")
        logging.error(traceback.format_exc())
        raise

    finally:
        mt5.shutdown()

@general_bp.route('/full_history')
def full_history():
    if 'user' not in session:
        return redirect(url_for('auth.login'))
        
    try:
        # Try to get trade history
        trade_history = fetch_trade_history(200)  # Show more trades
        
        if not trade_history:
            flash("No trade history found for the last 30 days", "info")
            trade_history = []
            
    except RuntimeError as e:
        # Handle expected errors (like MT5 connection issues)
        flash(f"Could not connect to MetaTrader 5: {str(e)}", "warning")
        trade_history = []
        
    except Exception as e:
        # Handle unexpected errors
        logging.error(f"Error in full_history route: {e}")
        logging.error(traceback.format_exc())
        flash("An unexpected error occurred while fetching trade history", "danger")
        trade_history = []

    return render_template('general/full_history.html', 
                         trade_history=trade_history,
                         username=session['user'].capitalize())

@general_bp.route('/close_all_pending', methods=['POST'])
def close_all_pending():
    # Implement logic to close all pending orders for the account
    # Example:
    if not mt5.initialize():
        flash("Failed to initialize MetaTrader 5.", "danger")
        return redirect(url_for('general.trade_profile'))
    pending_orders = mt5.orders_get()
    closed = 0
    for order in pending_orders or []:
        if order.type in [mt5.ORDER_TYPE_BUY_LIMIT, mt5.ORDER_TYPE_SELL_LIMIT, mt5.ORDER_TYPE_BUY_STOP, mt5.ORDER_TYPE_SELL_STOP]:
            request = {
                "action": mt5.TRADE_ACTION_REMOVE,
                "symbol": order.symbol,
                "order": order.ticket,
            }
            result = mt5.order_send(request)
            if result.retcode == mt5.TRADE_RETCODE_DONE:
                closed += 1
    mt5.shutdown()
    flash(f"Closed {closed} pending orders.", "success")
    return redirect(url_for('general.trade_profile'))

@general_bp.route('/close_all_open', methods=['POST'])
def close_all_open():
    # Implement logic to close all open trades for the account
    if not mt5.initialize():
        flash("Failed to initialize MetaTrader 5.", "danger")
        return redirect(url_for('general.trade_profile'))
    open_trades = mt5.positions_get()
    closed = 0
    for trade in open_trades or []:
        symbol = trade.symbol
        volume = trade.volume
        order_type = trade.type
        price = mt5.symbol_info_tick(symbol).bid if order_type == mt5.ORDER_TYPE_BUY else mt5.symbol_info_tick(symbol).ask
        close_request = {
            "action": mt5.TRADE_ACTION_DEAL,
            "symbol": symbol,
            "volume": volume,
            "type": mt5.ORDER_TYPE_SELL if order_type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY,
            "position": trade.ticket,
            "price": price,
            "deviation": 20,
            "magic": 0,
            "comment": "Closed by bulk action"
        }
        result = mt5.order_send(close_request)
        if result.retcode == mt5.TRADE_RETCODE_DONE:
            closed += 1
    mt5.shutdown()
    flash(f"Closed {closed} open trades.", "success")
    return redirect(url_for('general.trade_profile'))
