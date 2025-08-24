import webview
import threading
from app import app, socketio

def start_server():
    """Start the Flask server in a separate thread"""
    socketio.run(app, host='127.0.0.1', port=5000, debug=False, allow_unsafe_werkzeug=True)

def main():
    # Start Flask server in a separate thread
    server_thread = threading.Thread(target=start_server)
    server_thread.daemon = True
    server_thread.start()

    # Create a window with PyWebView
    webview.create_window(
        title='SMB - Signal Parser',
        url='http://127.0.0.1:5000',
        width=1024,
        height=768,
        resizable=True,
        text_select=True
    )
    
    # Start the PyWebView application
    webview.start()

if __name__ == '__main__':
    main()
