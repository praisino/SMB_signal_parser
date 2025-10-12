import MetaTrader5 as mt5
import logging
from models import db, GroupOrder
import json
import time


# mt5 order types id mapping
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

def initialize_mt5():
    if not mt5.initialize():
        logging.error(f"MT5 Initialization failed: {mt5.last_error()}")
        raise RuntimeError("MT5 Initialization failed.")

def get_account_details():
    initialize_mt5()
    account_details = mt5.account_info()._asdict() if mt5.account_info() else {}
    mt5.shutdown()
    return account_details

def fetch_open_trades():
    """
    Fetch open trades for the currently logged-in account.
    """
    try:
        initialize_mt5()
        trades = mt5.positions_get()
        if trades is None:
            logging.debug("mt5.positions_get() returned None")
            raise Exception("Failed to fetch open trades.")

        open_trades = []
        for trade in trades:
            open_trades.append({
                "ticket": trade.ticket,
                "symbol": trade.symbol,
                "volume": trade.volume,
                "profit": round(trade.profit, 2),
                "current_price": trade.price_current,
                "stop_loss": trade.sl,
                "take_profit": trade.tp,
                "order_type": mt5_order_types.get(str(trade.type), "UNKNOWN"),  # convert to string and map mt5 order types to string
            })
        return open_trades
    finally:
        try:
            mt5.shutdown()
        except Exception:
            pass

def fetch_pending_orders():
    """
    Fetch pending orders for the currently logged-in account.
    """
    try:
        initialize_mt5()
        orders = mt5.orders_get()
        if orders is None:
            logging.debug("mt5.orders_get() returned None")
            raise Exception("Failed to fetch pending orders.")

        pending_orders = []
        for order in orders:
            # Get fresh market price
            tick = mt5.symbol_info_tick(order.symbol)
            if tick is None:
                logging.warning(f"Could not get current price for {order.symbol}")
                continue

            # Calculate correct market price based on order type
            is_buy = order.type in [mt5.ORDER_TYPE_BUY_LIMIT, mt5.ORDER_TYPE_BUY_STOP]
            market_price = tick.ask if is_buy else tick.bid
            # Determine symbol precision (digits). The TradeOrder object may not
            # include `digits`, so fetch it from symbol_info instead. Fall back to
            # 5 decimals if unavailable.
            symbol_info = mt5.symbol_info(order.symbol)
            digits = getattr(symbol_info, 'digits', None) if symbol_info else None
            if digits is None:
                try:
                    # some MT5 wrappers expose `digits` on the tick
                    digits = getattr(tick, 'digits', None)
                except Exception:
                    digits = None
            if digits is None:
                digits = 5

            try:
                market_entry_diff = abs(round(market_price - order.price_open, digits))
            except Exception as e:
                logging.error(f"Error calculating price difference for order {order.ticket}: {e}")
                market_entry_diff = 0

            pending_orders.append({
                "ticket": order.ticket,
                "symbol": order.symbol,
                "entry_price": round(order.price_open, digits),
                "stop_loss": round(order.sl, digits) if order.sl else None,
                "take_profit": round(order.tp, digits) if order.tp else None,
                "market_entry_price": round(market_price, digits),
                "market_entry_difference": market_entry_diff,
                "volume": order.volume_current,  # Added volume
                "close": "", # Placeholder for close column
                "manage": "", # Placeholder for manage column
                "order_type": mt5_order_types.get(str(order.type), "UNKNOWN"),
            })
        return pending_orders
    finally:
        try:
            mt5.shutdown()
        except Exception:
            pass

def place_trade(symbol, order_type, lot_size, stop_loss, tp, entry_price=None):
    """
    Places a trade order in MetaTrader 5.
    :param symbol: Trading symbol (e.g., "XAUUSD").
    :param order_type: Type of order (e.g., "BUY", "SELL", "BUY_LIMIT").
    :param lot_size: Size of the trade (e.g., 0.01).
    :param stop_loss: Stop-loss price.
    :param tp: Take-profit price.
    :param entry_price: Entry price for pending orders (optional).
    :param user: User model instance for tracking stats.
    :param sl_mgmt_type: Type of SL management ('default', 'break_even_basic', 'break_even_adv').
    """
    if not mt5.initialize():
        if not mt5.initialize():  # Try one more time
            raise RuntimeError("Failed to initialize MT5")
            
    try:
        # Always ensure symbol is selected before any operation
        if not mt5.symbol_select(symbol, True):
            mt5.shutdown()
            raise ValueError(f"Symbol {symbol} is not available or cannot be activated.")
            
        # Re-select symbol to ensure it's properly loaded
        mt5.symbol_select(symbol, True)
        # Map order_type string to MetaTrader5 constants
        mt5_order_types = {
            "BUY": mt5.ORDER_TYPE_BUY,
            "SELL": mt5.ORDER_TYPE_SELL,
            "BUY_LIMIT": mt5.ORDER_TYPE_BUY_LIMIT,
            "SELL_LIMIT": mt5.ORDER_TYPE_SELL_LIMIT,
            "BUY_STOP": mt5.ORDER_TYPE_BUY_STOP,
            "SELL_STOP": mt5.ORDER_TYPE_SELL_STOP,
        }

        if order_type not in mt5_order_types:
            raise ValueError(f"Invalid order type: {order_type}")

        # Ensure the symbol supports trading
        symbol_info = mt5.symbol_info(symbol)
        if not symbol_info or not symbol_info.visible:
            if not mt5.symbol_select(symbol, True):
                raise ValueError(f"Symbol {symbol} is not available or cannot be activated.")

        # Get available filling modes for the symbol
        filling_modes = symbol_info.filling_mode
        
        # Try different filling modes in order of preference
        if filling_modes == 0:  # If no specific filling mode is set
            filling_mode = mt5.ORDER_FILLING_IOC
        else:
            # Try each filling mode in order of preference
            if mt5.ORDER_FILLING_FOK & filling_modes:
                filling_mode = mt5.ORDER_FILLING_FOK
            elif mt5.ORDER_FILLING_IOC & filling_modes:
                filling_mode = mt5.ORDER_FILLING_IOC
            elif mt5.ORDER_FILLING_RETURN & filling_modes:
                filling_mode = mt5.ORDER_FILLING_RETURN
            else:
                # Default to IOC if no specific mode is supported
                filling_mode = mt5.ORDER_FILLING_IOC
                
        logging.debug(f"Using filling mode: {filling_mode} for symbol {symbol}")

        # Validate market prices
        tick = mt5.symbol_info_tick(symbol)
        if not tick:
            raise ValueError(f"Unable to retrieve market price for {symbol}.")
        current_ask = tick.ask
        current_bid = tick.bid

        # Determine action based on order type
        action = mt5.TRADE_ACTION_DEAL if order_type in ["BUY", "SELL"] else mt5.TRADE_ACTION_PENDING

        # Adjust price for pending orders
        if action == mt5.TRADE_ACTION_PENDING:
            if not entry_price:
                raise ValueError("Entry price is required for pending orders.")

            if order_type in ["BUY_LIMIT", "SELL_LIMIT"]:
                if order_type == "BUY_LIMIT" and entry_price >= current_ask:
                    raise ValueError(f"Invalid entry price for BUY_LIMIT. Entry price ({entry_price}) must be less than the current Ask ({current_ask}).")
                if order_type == "SELL_LIMIT" and entry_price <= current_bid:
                    raise ValueError(f"Invalid entry price for SELL_LIMIT. Entry price ({entry_price}) must be greater than the current Bid ({current_bid}).")

            if order_type in ["BUY_STOP", "SELL_STOP"]:
                if order_type == "BUY_STOP" and entry_price <= current_ask:
                    raise ValueError(f"Invalid entry price for BUY_STOP. Entry price ({entry_price}) must be greater than the current Ask ({current_ask}).")
                if order_type == "SELL_STOP" and entry_price >= current_bid:
                    raise ValueError(f"Invalid entry price for SELL_STOP. Entry price ({entry_price}) must be less than the current Bid ({current_bid}).")

            price = entry_price
        else:
            price = current_ask if order_type == "BUY" else current_bid

        # Create trade request
        trade_request = {
            "action": action,
            "symbol": symbol,
            "volume": lot_size,
            "type": mt5_order_types[order_type],
            "price": price,
            "sl": stop_loss,
            "tp": tp,
            "deviation": 20,  # Increased deviation for better fill probability
            "magic": 234000,
            "comment": "Trade from Signal Parser",
            "type_filling": filling_mode,
            "type_time": mt5.ORDER_TIME_GTC,  # Good Till Cancelled
            "expert": 0,  # Expert Advisor ID
        }

        logging.debug(f"Trade Request: {trade_request}")
        print("Trade Request:", trade_request)

        # Send the trade request
        result = mt5.order_send(trade_request)
        
        if result is None:
            raise ValueError("order_send() returned None")
            
        logging.debug(f"Trade Result: {result}")
        logging.debug(f"Return Code: {result.retcode}")
        logging.debug(f"Result Comment: {result.comment}")
        
        # Check specific return codes
        if result.retcode != mt5.TRADE_RETCODE_DONE:
            error_desc = {
                mt5.TRADE_RETCODE_REQUOTE: "Requote occurred",
                mt5.TRADE_RETCODE_REJECT: "Request rejected",
                mt5.TRADE_RETCODE_INVALID: "Invalid request",
                mt5.TRADE_RETCODE_INVALID_VOLUME: "Invalid volume",
                mt5.TRADE_RETCODE_INVALID_PRICE: "Invalid price",
                mt5.TRADE_RETCODE_INVALID_STOPS: "Invalid stops",
            }.get(result.retcode, f"Unknown error code: {result.retcode}")
            
            raise ValueError(f"Trade failed: {result.comment}. {error_desc}")
            
        logging.info(f"Trade successful - Ticket ID: {result.order}")
                
        return result.order
    finally:
        mt5.shutdown()

def modify_order(ticket_id, SL, TP, volume):
    # Ensure the MetaTrader 5 terminal is initialized
    if not mt5.initialize():
        print("Failed to initialize MetaTrader 5.")
        return

    # Request the order by ticket ID
    orders = mt5.orders_get(ticket=ticket_id)

    if orders is None or len(orders) == 0:
        print(f"Order with ticket ID {ticket_id} not found.")
        mt5.shutdown()
        return

    order = orders[0]

    # Only modify pending orders (BUY LIMIT, SELL LIMIT, BUY STOP, SELL STOP)
    if order.type in [mt5.ORDER_TYPE_BUY_LIMIT, mt5.ORDER_TYPE_SELL_LIMIT, mt5.ORDER_TYPE_BUY_STOP, mt5.ORDER_TYPE_SELL_STOP]:
        # Create a request to modify the pending order with new SL and TP
        request = {
            "action": mt5.TRADE_ACTION_MODIFY,
            "symbol": order.symbol,
            "order": ticket_id,
            "sl": float(SL),
            "tp": float(TP),
            "price": order.price_open,  # Keep the same price of the pending order
            "type": order.type,
            "volume": float(volume),
            "deviation": 10,  # You can adjust the deviation value
            "magic": order.magic,
            "comment": order.comment,
            "type_filling": order.type_filling,
            "type_time": order.type_time
        }

        print("Request to modify order:", request)

        # Send the request to modify the pending order
        result = mt5.order_send(request)

         # Check if the result is None and handle it
        if result is None:
            print(f"Failed to modify order {ticket_id}. No result returned.")
        else:
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                print(f"Failed to update order. Error: {result.comment}")
            else:
                print(f"Order {ticket_id} updated successfully. SL: {SL}, TP: {TP}")
    else:
        print("The order is not a pending order and cannot be updated.")
    
    return result

def add_group_order(group_id, order_data):
    """Add a new order to a group."""
    order = GroupOrder(group_id=group_id, order_data=json.dumps(order_data))
    db.session.add(order)
    db.session.commit()

def get_group_order_count(group_id):
    """Get the number of orders for a group."""
    return db.session.query(GroupOrder).filter_by(group_id=group_id).count()

def get_group_order(group_id):
    """Retrieve all orders for a group."""
    orders = db.session.query(GroupOrder).filter_by(group_id=group_id).all()
    return [json.loads(order.order_data) for order in orders]

def get_group_orders():
    """Retrieve all group orders."""
    orders = db.session.query(GroupOrder).all()
    return {order.group_id: json.loads(order.order_data) for order in orders}

def delete_group_order(group_id):
    """Delete all orders for a group."""
    db.session.query(GroupOrder).filter_by(group_id=group_id).delete()
    db.session.commit()

def delete_all_group_orders():
    """Delete all group orders."""
    db.session.query(GroupOrder).delete()
    db.session.commit()

# Manage live trade SL management by checking get_group_orders() and update SLs accordingly. This should run in the background
def manage_live_trades(ticket_id=None, stop_loss=None, take_profit=None, volume=None):
    """
    If ticket_id is provided, update that trade's SL/TP/volume.
    If not, run background SL management for group orders.
    """
    import MetaTrader5 as mt5
    if ticket_id:
        if not mt5.initialize():
            return False
        position = mt5.positions_get(ticket=ticket_id)
        if not position:
            mt5.shutdown()
            return False
        symbol = position[0].symbol
        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": ticket_id,
            "symbol": symbol,
            "sl": float(stop_loss) if stop_loss else position[0].sl,
            "tp": float(take_profit) if take_profit else position[0].tp,
            "volume": float(volume) if volume else position[0].volume,
            "magic": 0,
            "comment": "SL/TP updated"
        }
        result = mt5.order_send(request)
        mt5.shutdown()
        return result.retcode == mt5.TRADE_RETCODE_DONE

