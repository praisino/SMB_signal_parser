# socketio.py

from flask_socketio import SocketIO

socketio = SocketIO(
    cors_allowed_origins="*",
    async_mode='threading',
    ping_timeout=5000,
    ping_interval=2500,
    # logger=True,
    # engineio_logger=True,
    max_http_buffer_size=1e8
)