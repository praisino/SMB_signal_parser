import socketio
import time
import sys

s = socketio.Client(logger=True, engineio_logger=True)

@s.on('connect', namespace='/account_info')
def on_connect():
    print('[client] connected to /account_info')
    # subscribe to BTCUSDm
    s.emit('subscribe_to_market_price', {'symbol': 'BTCUSDm'}, namespace='/account_info')

@s.on('account_info', namespace='/account_info')
def on_account_info(data):
    print('[client] account_info received at', time.time())
    print(data)

@s.on('disconnect', namespace='/account_info')
def on_disconnect():
    print('[client] disconnected')

if __name__ == '__main__':
    url = 'http://127.0.0.1:5000'
    try:
        s.connect(url, namespaces=['/account_info'])
        # wait a bit to receive messages
        time.sleep(20)
        s.disconnect()
    except Exception as e:
        print('client error:', e)
        sys.exit(1)
