"""Reusable, auditable analytics for the UCI Online Retail schema."""
from pathlib import Path
import pandas as pd
import numpy as np

REQUIRED = ['InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country']
ROOT = Path(__file__).resolve().parent

def read_data(source):
    name = str(getattr(source, 'name', source)).lower()
    if name.endswith('.xlsx'):
        return pd.read_excel(source, dtype={'InvoiceNo':str,'StockCode':str})
    return pd.read_csv(source, compression='infer', dtype={'InvoiceNo':str,'StockCode':str})

def clean_data(raw):
    missing = set(REQUIRED) - set(raw.columns)
    if missing:
        raise ValueError('Missing columns: ' + ', '.join(sorted(missing)))
    d = raw[REQUIRED].copy()
    audit = {'Input rows':len(d), 'Exact duplicate rows':int(d.duplicated().sum())}
    # There is no order-line ID: exact duplicates can be legitimate; report the assumption.
    d = d.drop_duplicates().copy()
    for c in ['InvoiceNo','StockCode','Description','Country']:
        d[c] = d[c].astype('string').str.strip()
    d['CustomerID'] = d['CustomerID'].astype('string').str.replace(r'\.0$', '', regex=True).str.strip().replace('',pd.NA)
    d['InvoiceDate'] = pd.to_datetime(d['InvoiceDate'], errors='coerce', format='mixed')
    for c in ['Quantity','UnitPrice']:
        d[c] = pd.to_numeric(d[c], errors='coerce')
    invalid = (d['InvoiceDate'].isna() | d['InvoiceNo'].isna() | d['StockCode'].isna() |
               d['InvoiceNo'].eq('').fillna(True) | d['StockCode'].eq('').fillna(True) |
               ~np.isfinite(d['Quantity']) | ~np.isfinite(d['UnitPrice']) |
               (d['Quantity']==0) | (d['UnitPrice']<=0))
    audit['Invalid or non-positive-price rows'] = int(invalid.sum())
    d = d.loc[~invalid].copy()
    # Separate adjustments/cancellations from positive sales, even if invoice prefix is used.
    cancel = d['InvoiceNo'].str.upper().str.startswith('C', na=False)
    d['Type'] = np.where(cancel | (d['Quantity']<0), 'Cancellation / reversal', 'Sale')
    d['Value'] = np.where(d['Type'].eq('Sale'), abs(d['Quantity']*d['UnitPrice']), -abs(d['Quantity']*d['UnitPrice']))
    d['Description'] = d['Description'].fillna('Unknown product').replace('', 'Unknown product')
    d['Country'] = d['Country'].fillna('Unknown').replace('', 'Unknown')
    d['Date'] = d['InvoiceDate'].dt.normalize()
    audit['Usable rows'] = len(d)
    audit['Rows without customer ID'] = int(d['CustomerID'].isna().sum())
    return d, audit

def filter_data(d,start,end,countries=None):
    result = d[d['Date'].between(pd.Timestamp(start),pd.Timestamp(end))]
    if countries:
        result = result[result['Country'].isin(countries)]
    return result

def kpis(d):
    sales=d[d.Type.eq('Sale')]
    reversals=d[d.Type.ne('Sale')]
    gross=float(sales.Value.sum())
    reversal=float(-reversals.Value.sum())
    orders=int(sales.InvoiceNo.nunique())
    identified=sales.dropna(subset=['CustomerID'])
    customer_counts=identified.groupby('CustomerID').InvoiceNo.nunique()
    return {'Gross sales':gross,'Reversals':reversal,'Net revenue':gross-reversal,
            'Orders':orders,'AOV':gross/orders if orders else 0,
            'Customers':int(len(customer_counts)),
            'Repeat rate':float((customer_counts>1).mean()) if len(customer_counts) else 0,
            'Reversal share':reversal/gross if gross else None,
            'Units sold':float(sales.Quantity.sum()),'Identified sales share':float(identified.Value.sum()/gross) if gross else 0}

def monthly(d,start,end):
    idx=pd.period_range(pd.Timestamp(start),pd.Timestamp(end),freq='M')
    x=d.assign(Month=d.Date.dt.to_period('M')).groupby(['Month','Type']).Value.sum().unstack(fill_value=0)
    result=pd.DataFrame(index=idx)
    result['Gross sales']=x.get('Sale',pd.Series(dtype=float)).reindex(idx,fill_value=0)
    result['Reversals']=-x.get('Cancellation / reversal',pd.Series(dtype=float)).reindex(idx,fill_value=0)
    result['Net revenue']=result['Gross sales']-result['Reversals']
    result['Orders']=d[d.Type.eq('Sale')].groupby(d.Date.dt.to_period('M')).InvoiceNo.nunique().reindex(idx,fill_value=0)
    result.index=result.index.to_timestamp()
    return result.rename_axis('Month').reset_index()

def products(d):
    # Product identifiers are more stable than text descriptions.
    names=(d[d.Description.ne('Unknown product')].sort_values('InvoiceDate')
           .drop_duplicates('StockCode',keep='last').set_index('StockCode').Description)
    sale=d[d.Type.eq('Sale')]
    p=d.groupby('StockCode').Value.sum().rename('Net revenue').to_frame()
    p['Product']=p.index.map(names).fillna('Unknown product')
    p['Gross sales']=sale.groupby('StockCode').Value.sum()
    p['Units']=sale.groupby('StockCode').Quantity.sum()
    p['Orders']=sale.groupby('StockCode').InvoiceNo.nunique()
    p[['Gross sales','Units','Orders']]=p[['Gross sales','Units','Orders']].fillna(0)
    return p.reset_index().sort_values('Gross sales',ascending=False)

def rfm(d,end):
    s=d[d.Type.eq('Sale') & d.CustomerID.notna()]
    if s.empty:
        return pd.DataFrame(columns=['CustomerID','Recency','Frequency','Monetary','Segment'])
    r=s.groupby('CustomerID').agg(Last=('Date','max'),Frequency=('InvoiceNo','nunique'),Monetary=('Value','sum'))
    r['Recency']=(pd.Timestamp(end).normalize()+pd.Timedelta(days=1)-r.Last).dt.days
    # Median-based thresholds are descriptive, not churn predictions. Ties retain equal scores.
    recent=r.Recency<=r.Recency.median()
    frequent=r.Frequency>1
    high=r.Monetary>=r.Monetary.median()
    r['Segment']=np.select([recent&frequent&high, recent&frequent, ~recent&frequent, recent&~frequent],
                           ['Champions','Loyal / active','At-risk repeat','New / recent'],default='Inactive one-time')
    return r.drop(columns='Last').reset_index()

def forecast(d,start,end,horizon=8):
    # Fully observed Monday-Sunday weeks only, including weeks with no transactions.
    start=pd.Timestamp(start).normalize()
    end=pd.Timestamp(end).normalize()
    first=start+pd.Timedelta(days=(7-start.weekday())%7)
    last=end-pd.Timedelta(days=(end.weekday()-6)%7)
    weeks=pd.date_range(first+pd.Timedelta(days=6),last,freq='W-SUN')
    s=d[d.Type.eq('Sale')].set_index('Date').Value.resample('W-SUN').sum().reindex(weeks,fill_value=0)
    if len(s)<12:
        return None
    # Rolling-origin one-week predictions on last 4–8 weeks; no future values used.
    n=min(8,max(4,len(s)//4))
    test=s.iloc[-n:]
    rolling=s.shift(1).rolling(4).mean().loc[test.index]
    naive=s.shift(1).loc[test.index]
    mae=float((test-rolling).abs().mean())
    baseline=float((test-naive).abs().mean())
    history=list(s.astype(float))
    predictions=[]
    for _ in range(horizon):
        pred=float(np.mean(history[-4:]))
        predictions.append(pred)
        history.append(pred)
    future=pd.Series(predictions,index=pd.date_range(s.index[-1]+pd.Timedelta(days=7),periods=horizon,freq='W-SUN'))
    return {'history':s,'forecast':future,'mae':mae,'baseline_mae':baseline,'test_weeks':n}
