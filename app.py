"""Zephyrlink Fibre dashboard. Workora Data Analytics Task 5, by Y Yasaswini.

Run:  pip install -r requirements.txt
      streamlit run app.py
The data is made up for practice.
"""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

DATA = Path(__file__).parent / 'data'
st.set_page_config(page_title='Zephyrlink Fibre dashboard', layout='wide')


def inr(value):
    """Indian digit grouping: 6954510 -> 69,54,510."""
    whole = f'{value:.0f}'
    head, tail = whole[:-3], whole[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    return ','.join(([head] if head else []) + parts + [tail])


@st.cache_data
def load():
    bills = pd.read_csv(DATA / 'monthly_bills.csv')
    customers = pd.read_csv(DATA / 'customers.csv', parse_dates=['SignupDate', 'ChurnDate'])
    plans = pd.read_csv(DATA / 'plans.csv')
    cities = pd.read_csv(DATA / 'cities.csv')
    customers = customers.merge(cities[['City', 'Region']], on='City', how='left')
    bills = (bills.merge(customers[['CustomerID', 'City', 'Region', 'PaymentMethod', 'ChurnDate']],
                         on='CustomerID', how='left')
                  .merge(plans[['PlanID', 'PlanCategory']], on='PlanID', how='left'))
    bills['LeftThisMonth'] = bills['ChurnDate'].dt.strftime('%Y-%m') == bills['BillMonth']
    return bills


def month_label(month):
    return pd.Timestamp(month + '-01').strftime('%b %Y')

CATEGORIES = ['Basic', 'Standard', 'Premium', 'Ultra']
bills = load()
months = sorted(bills['BillMonth'].unique().tolist())

st.title('Zephyrlink Fibre: revenue and churn dashboard')
st.caption('Y Yasaswini · Workora Data Analytics Task 5 · made-up practice data')

# ---- filters -------------------------------------------------------------------------------
f1, f2, f3 = st.columns([2, 1, 1])
start, end = f1.select_slider('Date range (months)', options=months, value=(months[0], months[-1]),
                              format_func=month_label)
regions = f2.multiselect('Region', sorted(bills['Region'].unique().tolist()), placeholder='All regions')
categories = f3.multiselect('Plan category', CATEGORIES, placeholder='All categories')

view = bills[(bills['BillMonth'] >= start) & (bills['BillMonth'] <= end)]
if regions:
    view = view[view['Region'].isin(regions)]
if categories:
    view = view[view['PlanCategory'].isin(categories)]
if view.empty:
    st.warning('No bills match these filters. Clear a filter to see data.')
    st.stop()

# ---- KPI cards -----------------------------------------------------------------------------
revenue = view['AmountINR'].sum()
active = view.loc[view['BillMonth'] == end, 'CustomerID'].nunique()
leavers = view.loc[view['LeftThisMonth'], 'CustomerID'].nunique()
billed = view['CustomerID'].nunique()
churn = leavers / billed * 100
ticket = revenue / len(view)
period = month_label(start) if start == end else f'{month_label(start)} to {month_label(end)}'

k1, k2, k3, k4 = st.columns(4)
k1.metric('Total revenue', f'₹{revenue / 1e7:.2f} crore' if revenue >= 1e7 else f'₹{inr(revenue)}',
          help=f'Exact: ₹{inr(revenue)}', border=True)
k2.metric(f'Active users ({month_label(end)})', inr(active), border=True)
k3.metric('Churn %', f'{churn:.2f}%', help=f'{inr(leavers)} of {inr(billed)} customers', border=True)
k4.metric('Avg ticket size', f'₹{ticket:,.2f}', border=True)
st.caption(f'Period: {period}. Total revenue: ₹{inr(revenue)}. Churn: {inr(leavers)} of {inr(billed)} '
           'customers billed. Avg ticket size = revenue ÷ number of bills.')

# ---- charts --------------------------------------------------------------------------------
BLUE, ORANGE = '#0072B2', '#D55E00'


def bar(data, label, value, title, colour, fmt, order='-x'):
    """Horizontal bar chart starting at zero, with a value on each bar."""
    base = alt.Chart(data).encode(
        y=alt.Y(f'{label}:N', sort=order, title=None),
        x=alt.X(f'{value}:Q', title=title, scale=alt.Scale(domainMin=0, nice=True)),
        tooltip=[alt.Tooltip(f'{label}:N'), alt.Tooltip(f'{value}:Q', format=fmt, title=title)])
    text = base.mark_text(align='left', dx=4).encode(text=alt.Text(f'{value}:Q', format=fmt))
    return (base.mark_bar(color=colour) + text).properties(height=max(160, 32 * len(data)))


monthly = view.groupby('BillMonth', as_index=False)['AmountINR'].sum()
monthly['Month'] = monthly['BillMonth'].map(month_label)
monthly['Revenue'] = monthly['AmountINR'] / 1e5
st.subheader('Revenue by month (₹ lakh)')
st.altair_chart(
    alt.Chart(monthly).mark_line(point=True, color=BLUE).encode(
        x=alt.X('Month:O', sort=monthly['Month'].tolist(), title=None, axis=alt.Axis(labelAngle=-45)),
        y=alt.Y('Revenue:Q', title='Revenue (₹ lakh)', scale=alt.Scale(zero=True)),
        tooltip=['Month', alt.Tooltip('Revenue:Q', format='.2f')]))

c1, c2 = st.columns(2)
by_region = view.groupby('Region', as_index=False)['AmountINR'].sum()
by_region['Revenue'] = by_region['AmountINR'] / 1e5
c1.subheader('Revenue by region (₹ lakh)')
c1.altair_chart(bar(by_region, 'Region', 'Revenue', 'Revenue (₹ lakh)', BLUE, '.1f'))

left = view[view['LeftThisMonth']].groupby('PlanCategory')['CustomerID'].nunique()
all_billed = view.groupby('PlanCategory')['CustomerID'].nunique()
by_cat = (left.reindex(all_billed.index, fill_value=0) / all_billed * 100).rename('Churn').reset_index()
c2.subheader('Churn % by plan category')
c2.altair_chart(bar(by_cat, 'PlanCategory', 'Churn', 'Churn (%)', ORANGE, '.2f'))

cities = view.groupby('City', as_index=False)['AmountINR'].sum().nlargest(10, 'AmountINR')
cities['Revenue'] = cities['AmountINR'] / 1e5
st.subheader('Top 10 cities by revenue (₹ lakh)')
st.altair_chart(bar(cities, 'City', 'Revenue', 'Revenue (₹ lakh)', BLUE, '.1f'))
