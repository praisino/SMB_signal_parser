from flask import render_template, session, redirect, url_for, request, jsonify, flash, copy_current_request_context
from datetime import datetime
import pytz
from . import general_bp
from .utils import initialize_mt5, get_account_details, fetch_open_trades, fetch_pending_orders, place_trade, modify_order, add_group_order, get_group_order, get_group_order_count, manage_live_trades
from .signal_parser import parse_signal_with_llm, clean_signals
import logging
import MetaTrader5 as mt5
import traceback
from config import redis_client

from threading import Thread
import time
from socketio_utils import socketio

logging.basicConfig(level=logging.DEBUG)

@general_bp.route('/link_account', methods=['GET', 'POST'])
def link_account_view():
    # Check if MT5 is initialized
    if not mt5.initialize():
        error_code, error_desc = mt5.last_error()
        logging.error(f"MT5 Initialization failed: {error_code}, {error_desc}")
        flash("MetaTrader 5 initialization failed. Please check your installation and try again.", "error")
        return redirect(url_for('general.user_profile'))

    # Check if already logged in
    account_info = mt5.account_info()
    if account_info is None or not account_info.login:
        if request.method == 'POST':
            # Get login credentials from the form
            login = request.form.get('login')
            password = request.form.get('password')
            server = request.form.get('server')

            # Attempt to log in to MT5
            if not mt5.login(login=int(login), password=password, server=server):
                error_code, error_desc = mt5.last_error()
                logging.error(f"MT5 Login failed: {error_code}, {error_desc}")
                flash(f"Failed to log in to MetaTrader 5: {error_desc}", "error")
            else:
                flash("Successfully logged in to MetaTrader 5!", "success")
                return redirect(url_for('general.user_profile'))
        else:
            # Render login form if not logged in
            return render_template('general/link_account.html')

    # Already logged in
    flash("Already logged in to MetaTrader 5!", "success")
    Thread(target=manage_live_trades, daemon=True).start()
    return redirect(url_for('general.user_profile'))


@general_bp.route('/user_profile')
def user_profile():
    if 'user' not in session:
        return redirect(url_for('auth.login'))

    username = session['user'].capitalize()
    user_timezone = session.get('timezone', 'UTC')
    current_time = datetime.now(pytz.timezone(user_timezone))

    try:
        account_details = get_account_details()
        
    except Exception as e:
        flash(f"Error retrieving account information: {e}", "danger")
        account_details = []
    




    return render_template(
        'general/user_profile.html',
        username=username,
        current_time=current_time,
        account_details=account_details,
        timezone=user_timezone,
    )


def account_info():
    while True:
        account_details = get_account_details()
        open_trades = fetch_open_trades()
        pending_orders = fetch_pending_orders()
        socketio.emit('account_info', {'account_details': account_details, 'open_trades': open_trades, 'pending_orders': pending_orders}, namespace='/account_info')
        time.sleep(2)

@socketio.on('connect', namespace='/account_info')
def on_connect():
    logging.info("Client connected to account_info namespace")
    Thread(target=account_info,daemon=True).start()


def fetch_market_price(symbol):
    while True:
        # Fetch market price from MetaTrader 5 or your trading API
        tick = mt5.symbol_info_tick(symbol)
        if tick:
            current_price = tick.ask  # Use `tick.bid` or other price data as needed
            socketio.emit('market_price', {'symbol': symbol, 'price': current_price}, namespace='/market_price')
        time.sleep(2)  # Adjust the interval based on your requirements

@socketio.on('subscribe_to_market_price', namespace='/market_price')
def handle_market_price_subscription(data):
    symbol = data.get('symbol')
    if symbol:
        logging.info(f"Client subscribed to market price updates for symbol: {symbol}")
        Thread(target=fetch_market_price, args=(symbol,), daemon=True).start()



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
        signal_text = request.form.get("signal", "").strip()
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
        

        # Adjust order type for pending orders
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
            "entry_price": entry_price,
            "lot_size": lot_size,
            "stop_loss": stop_loss,
            "take_profits": take_profits,
            "tickets": []
        }

        # Place trades
        for i in range(number_of_trades):
            logging.info(f"Placing trade {i + 1} of {number_of_trades}...")     
            tp = take_profits[i] if i < len(take_profits) else take_profits[-1]
            logging.info(f"order_type: {order_type}, lot_size: {lot_size}, stop_loss: {stop_loss}, tp: {tp}, symbol: {symbol}")
            ticket_id = place_trade(symbol, order_type, lot_size, stop_loss, tp, entry_price)
            group_data["tickets"].append(ticket_id)
            logging.info(f"Ticket ID: {ticket_id}")

        # Update group data
        group_data["no_of_trades"] = number_of_trades
        
        # stop losses should adjust based on sl_management option
        if sl_management == "break_even_advance":
            group_data["stop_losses"] = [group_data['stop_loss'], group_data['entry_price']] + group_data['take_profits'][:-1]
        elif sl_management == "break_even_basic":
            group_data["stop_losses"] = group_data['stop_losses'] = [group_data['stop_loss']]+[group_data['entry_price']]*(group_data['no_of_trades']-1)
        else:
            group_data["stop_losses"] = [group_data['stop_loss']]*group_data['no_of_trades']



        # Save group data
        add_group_order(group_id, group_data)


        # Preview group data
        logging.info(f"Group data from db: {get_group_order(group_id)}")
        logging.info(f"Group data count: {get_group_order_count(group_id)}")
        logging.info(f"Group Data: {group_data}")



        flash("Trades placed successfully!", "success")
        return redirect(url_for("general.user_profile", account_id=account_id))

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

    return redirect(url_for("general.user_profile", account_id=request.form.get("account_id")))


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
        return redirect (url_for('general.user_profile'))
        
    else:
        # Render the trade management page
        order = mt5.orders_get(ticket=ticket_id)
        print("Order: ", order)
        if order is None:
            flash("Trade not found.", "danger")
            return redirect (url_for('general.user_profile'))
        else:
            return render_template('general/manage_order.html', order=order)
        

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

    return redirect(url_for('general.user_profile'))


