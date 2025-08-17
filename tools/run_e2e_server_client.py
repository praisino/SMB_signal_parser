import subprocess
import sys
import time
import socket
import os
import signal
import threading

# Paths
ROOT = os.path.dirname(os.path.dirname(__file__))
VENV_PY = os.path.join(ROOT, '.venv', 'Scripts', 'python.exe')
APP_PY = os.path.join(ROOT, 'app.py')

if not os.path.exists(VENV_PY):
    print('venv python not found at', VENV_PY)
    sys.exit(1)

print('Starting server...')
server = subprocess.Popen([VENV_PY, APP_PY], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

# Stream server output in background
def stream_output(proc):
    for line in proc.stdout:
        print('[server]', line.rstrip())

t = threading.Thread(target=stream_output, args=(server,), daemon=True)
t.start()

# Wait for port 5000 to be accepting
for _ in range(60):
    try:
        s = socket.create_connection(('127.0.0.1', 5000), timeout=1)
        s.close()
        print('Server listening on 127.0.0.1:5000')
        break
    except Exception:
        time.sleep(0.5)
else:
    print('Server did not start in time')
    server.terminate()
    sys.exit(2)

# Now run a small socketio client
import socketio

s = socketio.Client(logger=False, engineio_logger=False)

@s.on('connect', namespace='/account_info')
def on_connect():
    print('[client] connected to /account_info')
    s.emit('subscribe_to_market_price', {'symbol': 'BTCUSDm'}, namespace='/account_info')

@s.on('account_info', namespace='/account_info')
def on_account_info(data):
    print('[client] account_info at', time.time())
    print(data)

@s.on('disconnect', namespace='/account_info')
def on_disconnect():
    print('[client] disconnected')

try:
    s.connect('http://127.0.0.1:5000', namespaces=['/account_info'])
    time.sleep(20)
    s.disconnect()
except Exception as e:
    print('client error', e)

print('Shutting down server...')
server.terminate()
server.wait(timeout=5)
print('Done')
