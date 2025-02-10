# MT5 Trading App
================

A web-based application for MetaTrader 5 (MT5) trading, built with Flask and utilizing Socket.IO for real-time updates.

## Features

* User authentication and profile management
* Linking of MetaTrader 5 accounts for trading
* Real-time account information and trade updates
* Market price updates for subscribed symbols
* Trade signal parsing and execution

## Requirements

* Python 3.x
* Flask
* MetaTrader 5 API
* Socket.IO for real-time updates

## Installation

1. Clone the repository
2. Install dependencies with `pip install -r requirements.txt`
3. Configure MetaTrader 5 API credentials
4. Run the application with `flask run`

## Usage

1. Register and log in to access the user profile
2. Link a MetaTrader 5 account for trading
3. View real-time account information and trade updates
4. Subscribe to market price updates for specific symbols
5. Parse and execute trade signals

## Project Structure

* `app.py`: Main application file
* `models.py`: Database models
* `general`: General routes and templates
* `auth`: Authentication routes and templates
* [migrations](cci:1://file:///c:/Users/praise.taiwo/Documents/Forex%20App/fx_trading_app/migrations/env.py:74:0-106:36): Database migration scripts
* `socketio_utils`: Socket.IO utility functions
* `config.py`: Configuration file
* `requirements.txt`: Dependencies file

## Contributing

Contributions are welcome! Please submit a pull request with your changes.

## License

This project is licensed under the MIT License.