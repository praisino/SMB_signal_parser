from flask import render_template, session, redirect, url_for, request, jsonify, flash, copy_current_request_context
from datetime import datetime, timedelta
import json
import pytz
from . import general_bp
from .utils import initialize_mt5, get_account_details, fetch_open_trades, fetch_pending_orders, place_trade, modify_order, add_group_order, get_group_order, get_group_order_count, manage_live_trades
from .signal_parser import parse_signal_with_llm, clean_signals
from .ocr_utils import extract_text_from_image
import logging
import MetaTrader5 as mt5
import traceback

from threading import Thread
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

@general_bp.route('/link_account', methods=['GET', 'POST'])
def link_account():
    if request.method == 'POST':
        login = request.form.get('login')
        password = request.form.get('password')
        server = request.form.get('server')

        if not (login and password and server):
            flash("All fields are required.", "error")
            return render_template('general/link_account.html')

        mt5_default_path = get_mt5_install_path()
        if not mt5_default_path:
            flash("MetaTrader 5 installation not found.", "error")
            return render_template('general/link_account.html')

        mt5_config_path = os.path.join(mt5_default_path, "config")
        terminal_ini_path = os.path.join(mt5_config_path, "terminal.ini")
        os.makedirs(mt5_config_path, exist_ok=True)

        ini_content = f"""[Common]
Login={login}
Password={password}
Server={server}
AlgoTrading=1
WebRequestAllowURLs=https://api.myservice.com,https://another.api

[Experts]
AllowLiveTrading=1
AllowDllImport=1
Enabled=1
"""

        with open(terminal_ini_path, "w") as f:
            f.write(ini_content)

        terminal_exe = os.path.join(mt5_default_path, "terminal64.exe")
        if not os.path.exists(terminal_exe):
            terminal_exe = os.path.join(mt5_default_path, "terminal.exe")
        if not os.path.exists(terminal_exe):
            flash("MetaTrader 5 terminal executable not found.", "error")
            return render_template('general/link_account.html')

        # Kill any running MetaTrader 5 terminals before launching a new one
        try:
            # /F = force, /IM = image name, /T = terminate child processes
            os.system('taskkill /F /IM terminal64.exe /T')
            os.system('taskkill /F /IM terminal.exe /T')
            
            time.sleep(2)  # Give it a moment to close
        except Exception as e:
            logging.warning(f"Could not close existing MT5 terminals: {e}")

        try:
            subprocess.Popen([terminal_exe, "/config:config\\terminal.ini"], cwd=mt5_default_path)
            flash("MetaTrader 5 launched with your credentials.", "success")
        except Exception as e:
            flash(f"Failed to launch MetaTrader 5: {e}", "error")
            return render_template('general/link_account.html')

        return redirect(url_for('general.trade_profile'))

    return render_template('general/link_account.html')


@general_bp.route('/trade_profile')
def trade_profile():
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    username = session['user'].capitalize()
    user_timezone = session.get('timezone', 'UTC')
    current_time = datetime.now(pytz.timezone(user_timezone))

    try:
        account_details = get_account_details()
        print(account_details)
        
    except Exception as e:
        flash(f"Error retrieving account information: {e}", "danger")
        account_details = []
    


    return render_template(
        'general/trade_profile.html',
        username=username,
        current_time=current_time,
        account_details=account_details,
        timezone=user_timezone,
    )


def account_info(app):
    with app.app_context():
        last_data = {
            'account_details': None,
            'open_trades': None,
            'pending_orders': None,
            'trade_history': None
        }
        
        while True:
            try:
                # Collect new data
                new_data = {}
                
                try:
                    new_data['account_details'] = get_account_details()
                except Exception as e:
                    logging.info(f"Failed to get account details: {e}")
                    new_data['account_details'] = last_data.get('account_details', {})

                try:
                    new_data['open_trades'] = fetch_open_trades()
                except Exception as e:
                    # Treat transient failures as None so we don't emit empty lists
                    # which cause the UI to flicker between data and empty state.
                    logging.debug(f"No open trades available (transient): {e}")
                    new_data['open_trades'] = None

                try:
                    new_data['pending_orders'] = fetch_pending_orders()
                except Exception as e:
                    logging.debug(f"No pending orders available (transient): {e}")
                    new_data['pending_orders'] = None

                try:
                    new_data['trade_history'] = fetch_trade_history(5)
                except Exception as e:
                    logging.debug(f"No trade history available (transient): {e}")
                    new_data['trade_history'] = None

                # Check if there are meaningful changes. Ignore keys where
                # the freshly fetched value is None (transient failure)
                has_changes = any(
                    (new_data.get(key) is not None) and (
                        json.dumps(new_data.get(key)) != json.dumps(last_data.get(key))
                    )
                    for key in new_data
                )

                if has_changes:
                    try:
                        from .sl_manager import check_and_update_group_sl

                        check_and_update_group_sl(new_data['open_trades'])
                    except Exception as e:
                        logging.info(f"SL manager not applied: {e}")

                    socketio.emit('account_info', new_data, namespace='/account_info')
                    # Update last_data only for keys with non-None values so
                    # we don't overwrite valid cached state with transient None
                    for k, v in new_data.items():
                        if v is not None:
                            last_data[k] = v
                    
            except Exception as e:
                logging.error(f"Error in account_info thread: {e}")
                
            # Sleep between polls. Increase to reduce load and UI flicker when
            # MT5 has intermittent connectivity issues.
            time.sleep(POLL_INTERVAL_SECONDS)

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
    """Fetch and emit market price updates."""
    from . import utils
    import time
    
    # Initialize MT5 once at the start
    if not mt5.initialize():
        utils.initialize_mt5()
    
    # Enable symbol for market data
    if not mt5.symbol_select(symbol, True):
        logging.error(f"Failed to enable symbol {symbol}")
        return
    
    # Cache for last emitted price
    last_data = {'bid': None, 'ask': None}
        
    while True:
        try:
            tick = mt5.symbol_info_tick(symbol)
            if tick:
                # Check if price has changed
                if tick.bid != last_data['bid'] or tick.ask != last_data['ask']:
                    data = {
                        'symbol': symbol,
                        'bid': tick.bid,
                        'ask': tick.ask,
                        'spread': mt5.symbol_info(symbol).spread
                    }
                    socketio.emit('market_price', data, namespace='/market_price')
                    
                    # Update last emitted price
                    last_data['bid'] = tick.bid
                    last_data['ask'] = tick.ask
                
        except Exception as e:
            logging.error(f"Error fetching price: {e}")
            if not mt5.initialize():
                utils.initialize_mt5()
                
        time.sleep(2)  # Update every 2 seconds

@socketio.on('subscribe_to_market_price', namespace='/market_price')
def handle_market_price_subscription(data):
    symbol = data.get('symbol')
    if not symbol:
        return

    logging.info(f"Client subscribed to market price updates for symbol: {symbol}")

    # Stop any existing thread for this symbol (if exists)
    if hasattr(handle_market_price_subscription, 'threads'):
        old_threads = handle_market_price_subscription.threads.get(symbol, [])
        for thread in old_threads:
            thread.join(timeout=1)
    else:
        handle_market_price_subscription.threads = {}
        
    # Start new thread
    thread = Thread(target=fetch_market_price, args=(symbol,), daemon=True)
    handle_market_price_subscription.threads[symbol] = [thread]
    thread.start()



@general_bp.route('/account_trade/<int:account_id>', methods=["GET", "POST"])
def account_trade(account_id):
    if 'user' not in session:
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
        return render_template('general/account_trade.html', account_id=account_id, account_info=None, trades=None)

    # Handle form submission for trading signals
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
                parsed_data = parse_signal_with_llm(clean_signals(signal_text))

                # Log the parsed data
                logging.info(f"Parsed data: {parsed_data}") 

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
            ticket_id = place_trade(symbol, order_type, lot_size, stop_loss, tp, entry_price)
            group_data["tickets"].append(ticket_id)
            logging.info(f"Ticket ID: {ticket_id}")

        
        # Save group data
        logging.info(f"Saving group data: /n {group_data}")
        add_group_order(group_id, group_data)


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
        initialize_mt5()
        history = mt5.history_deals_get(datetime.now() - timedelta(days=30), datetime.now())
        trades = []
        mt5_order_types = {
            "0": "BUY",
            "1": "SELL",
            "2": "BUY_LIMIT",
            "3": "SELL_LIMIT",
            "4": "BUY_STOP",
            "5": "SELL_STOP",
            "6": "BUY_STOP_LIMIT",
            "7": "SELL_STOP_LIMIT",
        }
        if history:
            for deal in history[-n:]:
                if deal.type != 0:
                    trades.append({
                        "id": deal.ticket,
                        "symbol": deal.symbol,
                        "order_type": mt5_order_types.get(str(deal.type), "UNKNOWN"),
                        "volume": deal.volume,
                        "profit": round(deal.profit, 2),
                        "price": deal.price,
                        "current_price": None,  # Not applicable for historical deals
                        "stop_loss": getattr(deal, "sl", None),
                        "take_profit": getattr(deal, "tp", None),
                        "time": datetime.fromtimestamp(deal.time).strftime('%Y-%m-%d %H:%M:%S'),
                        "comment": deal.comment,
                    })
        return trades[::-1]

    except Exception as e:
        logging.error(f"Error fetching trade history: {e}")
        raise
    finally:
        mt5.shutdown()

@general_bp.route('/full_history')
def full_history():
    try:
        trade_history = fetch_trade_history(200)  # Show more trades
    except Exception as e:
        flash(f"Error fetching trade history: {e}", "danger")
        trade_history = []
    return render_template('general/full_history.html', trade_history=trade_history)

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
