import MetaTrader5 as mt5
import time
import logging
from .utils import get_group_orders, manage_live_trades
from socketio_utils import socketio
import json

logging.basicConfig(level=logging.INFO)

def check_and_update_group_sl(open_trades):
    """
    Improved group SL management:
    - For pending groups: activate if any ticket is open.
    - For active groups: update SLs and status based on open trades.
    """
    from models import db, GroupOrder
    group_orders = get_group_orders()
    open_trade_tickets = {trade["ticket"] for trade in open_trades}

    for group_id, group_data in group_orders.items():
        tickets = group_data.get("tickets", [])
        stop_losses = group_data.get("stop_losses", [])
        order_type = group_data.get("order_type")
        status = group_data.get("status")
        no_of_trades = group_data.get("no_of_trades", len(tickets))

        # Find which group tickets are still open
        active_ticket_ids = [ticket for ticket in tickets if ticket in open_trade_tickets]
        active_trade_count = len(active_ticket_ids)

        # 1. Pending -> Active
        if status == "pending" and active_trade_count > 0:
            group_data["status"] = "active"
            # Save to DB
            GroupOrder.query.filter_by(group_id=group_id).update({"order_data": json.dumps(group_data)})
            db.session.commit()
            logging.info(f"Group {group_id} status updated to ACTIVE.")

        # 2. Active group logic
        if status == "active":
            # 3. If no active trades, attempt retries before closing to
            # account for transient/network glitches.
            if active_trade_count == 0:
                attempts = int(group_data.get("close_attempts", 0)) + 1
                group_data["close_attempts"] = attempts
                # Persist the attempt count so future checks see it
                GroupOrder.query.filter_by(group_id=group_id).update({"order_data": json.dumps(group_data)})
                db.session.commit()
                logging.info(f"Group {group_id} has no active trades (attempt {attempts}/3).")
                # Only close after 3 consecutive empty checks
                if attempts >= 3:
                    group_data["status"] = "closed"
                    # remove the attempts counter when closing
                    group_data.pop("close_attempts", None)
                    GroupOrder.query.filter_by(group_id=group_id).update({"order_data": json.dumps(group_data)})
                    db.session.commit()
                    logging.info(f"Group {group_id} status updated to CLOSED after {attempts} attempts.")
                else:
                    logging.info(f"Will re-check group {group_id} later before closing.")
                continue
            else:
                # Reset close attempts when trades are present again
                if "close_attempts" in group_data:
                    group_data.pop("close_attempts", None)
                    GroupOrder.query.filter_by(group_id=group_id).update({"order_data": json.dumps(group_data)})
                    db.session.commit()

            if active_trade_count < no_of_trades:
                # Update no_of_trades and store active_ticket_ids
                group_data["no_of_trades"] = active_trade_count
                group_data["active_ticket_ids"] = active_ticket_ids
                GroupOrder.query.filter_by(group_id=group_id).update({"order_data": json.dumps(group_data)})
                db.session.commit()
                logging.info(f"Group {group_id} active trades reduced to {active_trade_count}.")

                # Update SL for all active tickets
                sl_index = 0
                if active_trade_count > 0:
                    if active_trade_count == no_of_trades:
                        sl_index = 0
                    else:
                        sl_index = - (active_trade_count + 1)
            

                # Ensure sl_index is within bounds
                if abs(sl_index) <= len(stop_losses):
                    new_sl = stop_losses[sl_index]
                    logging.info(f"New SL for group {group_id} is {new_sl} at index {sl_index}.")
                    for ticket in active_ticket_ids:
                        trade = next((t for t in open_trades if t["ticket"] == ticket), None)
                        if trade and trade["stop_loss"] != new_sl:
                            result = manage_live_trades(ticket_id=ticket, stop_loss=new_sl)
                            logging.info(f"Updated SL for ticket {ticket} to {new_sl}: {result}")
                            socketio.emit('sl_update', {
                                'group_id': group_id,
                                'ticket_id': ticket,
                                'new_stop_loss': new_sl
                            }, namespace='/account_info')
                else:
                    logging.warning(f"SL index {sl_index} out of bounds for stop_losses list (len={len(stop_losses)}) in group {group_id}")

