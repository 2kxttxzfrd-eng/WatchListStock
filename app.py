import streamlit as st
import yfinance as yf
import pandas as pd
import plotly.graph_objects as go
import pytz
from datetime import datetime, timedelta

# Set page configuration
st.set_page_config(page_title="Rule-Based Rebound System", page_icon="☕", layout="wide")

st.title("Watch List Stock")

# 1. User Input: Stock Symbol
symbols_input = st.text_input("Enter Stock Symbols (comma-separated):", "TSLA, HOOD, SOFI, RDDT, PLTR, AVGO").upper()
symbols_list = [s.strip() for s in symbols_input.split(',') if s.strip()]

# User Inputs for Thresholds
col1, col2 = st.columns(2)
with col1:
    dip_threshold = st.number_input("Dip Threshold (%)", min_value=0.0, max_value=20.0, value=1.0, step=0.1)
with col2:
    recovery_threshold = st.number_input("Recovery Threshold (%)", min_value=0.0, max_value=20.0, value=1.0, step=0.1)

# Suggestion: Volume Factor
volume_factor = 1.2 # Volume must be 20% higher than average to be significant (hardcoded suggestion)

if st.button("Refresh Data"):
    st.rerun()

for symbol in symbols_list:
    st.markdown("---")
    st.header(f"Analysis for {symbol}")
    try:
        # 2. Search for Daily Price
        #    We'll fetch history. Let's get the last month to show a trend.
        stock = yf.Ticker(symbol)
        
        # specific period: 1 month, interval: 1 day
        hist = stock.history(period="1mo", interval="1d")
        
        if hist.empty:
            st.error(f"No data found for symbol '{symbol}'. Please check if it is correct.")
            continue
        else:
            # Display current info
            if len(hist) >= 2:
                current_price = hist['Close'].iloc[-1]
                previous_close = hist['Close'].iloc[-2]
                current_open = hist['Open'].iloc[-1]
                
                # Daily Change (vs Yesterday's Close)
                daily_change = current_price - previous_close
                daily_pct = (daily_change / previous_close) * 100

                # Fetch Intraday Data (Moved up for calculation)
                today_data = stock.history(period="1d", interval="5m")
                
                # Check for "First Rebound" Logic
                has_first_rebound = False
                rebound_price = 0
                dip_low = 0
                rebound_time = None
                
                if not today_data.empty:
                    day_open_intra = today_data['Open'].iloc[0]
                    target_dip_val = previous_close * (1 - dip_threshold/100)
                    
                    # State machine
                    found_dip = False
                    running_low = float('inf')
                    
                    for idx, row in today_data.iterrows():
                        price = row['Close']
                        low = row['Low']
                        
                        if not found_dip:
                            if price <= target_dip_val:
                                found_dip = True
                                running_low = low
                        else:
                            # We are in a dip, track the new low
                            if low < running_low:
                                running_low = low
                            
                            # Check if we recovered from this running low
                            target_rec_val = running_low * (1 + recovery_threshold/100)
                            if price >= target_rec_val:
                                has_first_rebound = True
                                rebound_price = price
                                dip_low = running_low
                                rebound_time = idx
                                break # Found the first rebound, stop looking

                # Intraday Change (vs Today's Open) - for "after market open" check
                intraday_change = current_price - current_open
                intraday_pct = (intraday_change / current_open) * 100

                # Check for "Dip and Recover" 
                # Logic: 
                # 1. Did it drop below Previous Close by 'dip_threshold' %?
                # 2. Did it recover from that Low by 'recovery_threshold' %?
                today_low = hist['Low'].iloc[-1]
                
                target_dip_price = previous_close * (1 - dip_threshold/100)
                target_recovery_price = today_low * (1 + recovery_threshold/100)
                
                has_dipped = today_low <= target_dip_price
                is_recovering = current_price >= target_recovery_price

                # 3. New Suggestion: Volume Confirmation
                # Check if today's volume is pacing higher than average (simple approximation)
                avg_vol = hist['Volume'].mean()
                current_vol = hist['Volume'].iloc[-1]
                volume_spike = current_vol > (avg_vol * (len(stock.history(period="1d", interval="5m"))/78)) # roughly normalizing for time of day
                
                # We can essentially just utilize the raw volume for the 'last' bars if we had granular history
                # For now, let's keep it simple: Is current daily volume already significant?
                # A better proxy for intraday: Is the volume of the *last 5 mins* high?
                
                last_candle_vol = 0
                avg_candle_vol = 0
                recent_volume_spike = False

                # We need the intraday data earlier for this calculation
                if not today_data.empty:
                    last_candle_vol = today_data['Volume'].iloc[-1]
                    avg_candle_vol = today_data['Volume'].mean()
                    # Is the most recent buying pressure strong? (2x average 5-min volume)
                    recent_volume_spike = last_candle_vol > (avg_candle_vol * 1.5)

                # --- Bounce Calculation ---
                today_low_actual = hist['Low'].iloc[-1]
                if not today_data.empty:
                    today_low_actual = min(today_low_actual, today_data['Low'].min())
                
                bounce_pct = 0.0
                if today_low_actual > 0:
                    bounce_pct = ((current_price - today_low_actual) / today_low_actual) * 100
                # --------------------------

                # Display metrics
                st.subheader(f"Snapshot for {symbol}")
                col1, col2, col3, col4, col5 = st.columns(5)
                with col1:
                    st.metric(label="Current Price", value=f"${current_price:.2f}", delta=f"{daily_pct:.2f}% (Daily)")
                with col2:
                    st.metric(label="Open Price", value=f"${current_open:.2f}")
                with col3:
                    st.metric(label="Intraday Change", value=f"${intraday_change:.2f}", delta=f"{intraday_pct:.2f}% (Open)")
                with col4:
                    st.metric(label="Bounce from Low", value=f"{bounce_pct:.2f}%", delta=f"Low: ${today_low_actual:.2f}")
                with col5:
                    # Conversion to PST for display
                    current_time_pst = datetime.now(pytz.timezone('US/Pacific')).strftime('%Y-%m-%d %H:%M:%S %Z')
                    st.write(f"**Current Time:** {current_time_pst}")
                
            else:
                st.warning("Not enough data to calculate changes (need at least 2 days).")
                current_price = hist['Close'].iloc[-1]
                st.metric(label="Current Price", value=f"${current_price:.2f}")

            # NEW: Intraday Trend Chart
            st.subheader("Today's Intraday Trend (PST)")
            # today_hist variable name changed to today_data in the logic above, let's align
            today_hist = today_data

            if not today_hist.empty:
                # Convert timezone to PST
                today_hist.index = today_hist.index.tz_convert('US/Pacific')
                
                # Determine line color based on trend (Green for up, Red for down)
                day_open = today_hist['Open'].iloc[0]
                last_val = today_hist['Close'].iloc[-1]
                line_color = '#00C805' if last_val >= previous_close else '#FF5000'

                # Dynamic Marker Coloring for Alerts
                marker_colors = [line_color] * len(today_hist)
                marker_sizes = [4] * len(today_hist)
                
                # Identify the absolute lowest point in the intraday session
                min_price_idx = today_hist['Low'].idxmin()
                min_price_loc = today_hist.index.get_loc(min_price_idx)
                
                # Mark the lowest point
                marker_colors[min_price_loc] = 'purple' # Distinct color for low
                marker_sizes[min_price_loc] = 10        # Larger size
                
                # If the "Dip & Rally" alert is active, highlight the specific points
                # Use the calculated values from the loop
                target_dip_price = previous_close * (1 - dip_threshold/100)
                
                # Simplified coloring logic
                if has_first_rebound:
                    for i, price in enumerate(today_hist['Close']):
                        if price <= target_dip_price:
                            marker_colors[i] = '#FF0000' # Red for Dip Zone
                            marker_sizes[i] = 6 # Slightly smaller to emphasize the big circle
                        # We don't have the exact "recovery target" for every point easily mapable 
                        # without re-running logic, but let's highlight based on the detected dip_low
                        target_recovery_viz = dip_low * (1 + recovery_threshold/100)
                        if price >= target_recovery_viz:
                           marker_colors[i] = '#0000FF'
                           marker_sizes[i] = 6

                fig_today = go.Figure()
                fig_today.add_trace(go.Scatter(
                    x=today_hist.index,
                    y=today_hist['Close'],
                    mode='lines+markers',
                    name='Price',
                    line=dict(color=line_color, width=2),
                    marker=dict(size=marker_sizes, color=marker_colors)
                ))

                # Highlight the specific First Rebound Event with a big circle
                if has_first_rebound and rebound_time is not None:
                    # Convert rebound_time to PST to match chart
                    rebound_time_pst = rebound_time.tz_convert('US/Pacific')
                    
                    fig_today.add_trace(go.Scatter(
                        x=[rebound_time_pst],
                        y=[rebound_price],
                        mode='markers',
                        name='First Rebound',
                        marker=dict(
                            size=25,
                            color='rgba(0,0,0,0)', # Transparent fill
                            symbol='circle',
                            line=dict(color='blue', width=3) # Blue ring
                        ),
                        showlegend=False
                    ))
                    
                    # Add annotation specifically pointing to it
                    fig_today.add_annotation(
                        x=rebound_time_pst,
                        y=rebound_price,
                        text="First Rebound",
                        showarrow=True,
                        arrowhead=2,
                        ax=0,
                        ay=-40,
                        arrowcolor="blue",
                        font=dict(color="blue")
                    )

                # Annotation for the Lowest Point
                min_time_pst = min_price_idx # It's already index (timestamp)
                min_val = today_hist.loc[min_price_idx]['Low']
                
                fig_today.add_annotation(
                    x=min_time_pst,
                    y=min_val,
                    text=f"Low: ${min_val:.2f}",
                    showarrow=True,
                    arrowhead=1,
                    ax=0,
                    ay=40, # Point up from below
                    arrowcolor="purple",
                    font=dict(color="purple")
                )

                # Reference line for Previous Close
                fig_today.add_hline(
                    y=previous_close, 
                    line_dash="dot", 
                    line_color="gray", 
                    annotation_text="Prev Close", 
                    annotation_position="bottom right"
                )

                # 1. Dip Threshold Line (Red)
                # Helps visualize the "Tripwire" for the decline
                fig_today.add_hline(
                    y=target_dip_price, 
                    line_dash="dash", 
                    line_color="red", 
                    annotation_text=f"Dip Target (-{dip_threshold}%)", 
                    annotation_position="bottom left"
                )

                # 2. Recovery Target Line (Blue)
                # Only show this if the stock has actually dipped, to show the target to beat
                if has_first_rebound:
                    target_rec_val_viz = dip_low * (1 + recovery_threshold/100)
                    fig_today.add_hline(
                        y=target_rec_val_viz, 
                        line_dash="dash", 
                        line_color="blue", 
                        annotation_text=f"Rebound Target (${target_rec_val_viz:.2f})", 
                        annotation_position="top right"
                    )

                # Calculate and plot 30-Day Average
                avg_30d = hist['Close'].mean()
                fig_today.add_hline(
                    y=avg_30d, 
                    line_dash="dash", 
                    line_color="#FFA500", 
                    annotation_text=f"30d Avg (${avg_30d:.2f})", 
                    annotation_position="top left"
                )

                fig_today.update_layout(
                    xaxis_title='Time (PST)',
                    yaxis_title='Price',
                    margin=dict(l=0, r=0, t=10, b=0),
                    height=300,
                    yaxis=dict(autorange=True)
                )
                st.plotly_chart(fig_today, use_container_width=True, key=f"intraday_{symbol}")
                
                st.caption(f"Note: Data is delayed by at least 15 minutes. Latest data point: {today_hist.index[-1].strftime('%H:%M %Z')}")
            else:
                st.info("Intraday data specifically for today is not available (Check if market is open).")

            # Show raw data
            with st.expander(f"View Raw Daily Data ({symbol})"):
                st.dataframe(hist.sort_index(ascending=False))

    except Exception as e:
        st.error(f"An error occurred for {symbol}: {e}")
