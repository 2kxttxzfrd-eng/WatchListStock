# Stock Uptick Tracker

A simple Streamlit application to track stock prices and generate alerts when a stock shows an uptick.

## Features

- **Symbol Search**: Enter any valid stock symbol (e.g., AAPL, GOOGL).
- **Daily Price Check**: Retrieves the latest daily data using `yfinance`.
- **Uptick Alert**: Automatically detects if the current price is higher than the previous close and displays a success alert.
- **Interactive Chart**: Visualizes the last 30 days of price movement with a candlestick chart.

## Prerequisites

- Python 3.8+
- internet connection (for fetching stock data)

## Setup and Run

1.  **Install dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

2.  **Run the app**:
    ```bash
    streamlit run app.py
    ```

3.  **View the app**:
    The app will open in your default web browser (usually at `http://localhost:8501`).
