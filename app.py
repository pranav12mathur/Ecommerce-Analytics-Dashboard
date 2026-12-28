from pathlib import Path
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from analytics import ROOT, read_data, clean_data, filter_data, kpis, monthly, products, rfm, forecast

st.set_page_config(page_title="Commerce Insights",page_icon="📊",layout="wide")
st.markdown("""<style>
.block-container{padding-top:2rem;max-width:1500px}
[data-testid="stMetric"]{border:1px solid rgba(130,145,160,.25);border-radius:12px;padding:16px 18px;}
[data-testid="stMetricValue"]{font-size:1.75rem}
</style>""",unsafe_allow_html=True)
COLORS=['#087F8C','#5D7EEA','#F2A65A','#8B5CF6','#D35D79']
def money(x):return f"£{x:,.0f}"
def pct(x):return f"{x:.1%}" if x is not None else 'N/A'
def plot(fig):
    fig.update_layout(margin=dict(l=8,r=8,t=16,b=10),legend_title_text='',hovermode='closest',colorway=COLORS)
    st.plotly_chart(fig,use_container_width=True)
def table(df):
    st.dataframe(df,use_container_width=True,hide_index=True)
def export(df,name):
    st.download_button('Download CSV',df.to_csv(index=False).encode(),name,'text/csv',key=name)
@st.cache_data(show_spinner='Loading and validating transactions...')
def load_local(path):
    return clean_data(read_data(path))
@st.cache_data(show_spinner='Loading your dataset...')
def load_upload(file):
    return clean_data(read_data(file))

st.sidebar.title('Commerce Insights')
pages=['Executive overview','Sales analytics','Product analytics','Customer analytics','Order analytics','Sales forecast','Data quality']
page=st.sidebar.radio('Analysis',pages)
st.sidebar.divider()
uploaded=st.sidebar.file_uploader('Use your own UCI-format data',type=['csv','xlsx'])
real=ROOT/'data'/'online_retail.csv.gz'
try:
    if uploaded:
        d,audit=load_upload(uploaded)
        source='Uploaded data · prices assumed GBP'
    elif real.exists():
        d,audit=load_local(real)
        source='UCI Online Retail · historical data · GBP'
    else:
        st.error('Dataset not found. Restore data/online_retail.csv.gz or upload a UCI-format CSV/XLSX file.')
        st.stop()
except Exception as e:
    st.error(f'Unable to load your data: {e}')
    st.stop()
if d.empty:
    st.warning('No valid transaction rows found.');st.stop()
st.sidebar.caption(source)
lo,hi=d.Date.min().date(),d.Date.max().date()
date=st.sidebar.date_input('Transaction dates',(lo,hi),min_value=lo,max_value=hi)
if not isinstance(date,(list,tuple)) or len(date)!=2:
    st.info('Select a start and end date.');st.stop()
start,end=date
countries=st.sidebar.multiselect('Countries',sorted(d.Country.unique().tolist()),placeholder='All countries')
f=filter_data(d,start,end,countries)
st.title(page)
st.caption(f'{start:%d %b %Y} – {end:%d %b %Y}  |  {source}')
if f.empty and page!='Data quality':
    st.warning('No transactions match these filters.');st.stop()
k=kpis(f)
m=monthly(f,start,end)
sales=f[f.Type.eq('Sale')]

if page=='Executive overview':
    cols=st.columns(4)
    for c,label,val in zip(cols,['Net revenue','Sales invoices','Avg order value','Known customers'],[money(k['Net revenue']),f"{k['Orders']:,}",money(k['AOV']),f"{k['Customers']:,}"]):
        c.metric(label,val)
    st.caption('Net revenue = positive sales less cancellation/reversal value. AOV uses positive sales invoices; identified customers only.')
    left,right=st.columns([2,1])
    with left:
        st.subheader('Monthly revenue')
        plot(px.line(m,x='Month',y=['Gross sales','Net revenue'],markers=True,labels={'value':'GBP'}))
    with right:
        st.subheader('Revenue bridge')
        fig=go.Figure(go.Waterfall(x=['Gross sales','Reversals','Net revenue'],measure=['absolute','relative','total'],y=[k['Gross sales'],-k['Reversals'],0],increasing={'marker':{'color':COLORS[0]}},decreasing={'marker':{'color':'#D35D79'}},totals={'marker':{'color':COLORS[1]}}))
        fig.update_yaxes(title='GBP');plot(fig)
    left,right=st.columns(2)
    with left:
        st.subheader('Top markets')
        c=f.groupby('Country',as_index=False).Value.sum().nlargest(10,'Value').sort_values('Value')
        plot(px.bar(c,x='Value',y='Country',orientation='h',labels={'Value':'Net revenue (£)'}))
    with right:
        st.subheader('Top products by gross sales')
        p=products(f).head(8).sort_values('Gross sales')
        plot(px.bar(p,x='Gross sales',y='StockCode',orientation='h',hover_data=['Product'],labels={'Gross sales':'Gross sales (£)'}))
    st.subheader('Business observations')
    if k['Gross sales']>0:
        st.write(f"• Reversals represent **{pct(k['Reversal share'])}** of gross sales in this selection. Review high-reversal products on the Order analytics page.")
        st.write(f"• Identified customers account for **{pct(k['Identified sales share'])}** of gross sales. Customer analysis excludes transactions without an ID.")
        st.write(f"• **{pct(k['Repeat rate'])}** of identified buyers placed more than one sales invoice within the selected dates.")
    st.caption('Partial first/last months may not be comparable to full months.')

elif page=='Sales analytics':
    cols=st.columns(3)
    cols[0].metric('Gross sales',money(k['Gross sales']))
    cols[1].metric('Net revenue',money(k['Net revenue']))
    cols[2].metric('Units sold',f"{k['Units sold']:,.0f}")
    st.subheader('Revenue and order trends')
    plot(px.bar(m,x='Month',y=['Gross sales','Reversals'],barmode='group',labels={'value':'GBP'}))
    plot(px.line(m,x='Month',y='Orders',markers=True))
    st.caption('Month buckets include partial months at the filter boundaries.')
    st.subheader('Market breakdown')
    g=f.groupby('Country',as_index=False).Value.sum().rename(columns={'Value':'Net revenue'})
    g=g.merge(sales.groupby('Country').InvoiceNo.nunique().rename('Orders'),on='Country',how='left').fillna({'Orders':0})
    g=g.sort_values('Net revenue',ascending=False)
    table(g);export(g,'market_breakdown.csv')
    st.subheader('When customers buy')
    if not sales.empty:
        heat=sales.assign(Day=sales.InvoiceDate.dt.day_name(),Hour=sales.InvoiceDate.dt.hour).pivot_table(index='Day',columns='Hour',values='Value',aggfunc='sum',fill_value=0).reindex(['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'],fill_value=0)
        plot(px.imshow(heat,aspect='auto',labels=dict(x='Hour of day',y='Day',color='Gross sales (£)'),color_continuous_scale='Teal'))

elif page=='Product analytics':
    p=products(f)
    n=st.slider('Products in chart',5,30,10)
    metric=st.selectbox('Rank by',['Gross sales','Net revenue','Units','Orders'])
    top=p.nlargest(n,metric).sort_values(metric)
    st.subheader('Top-performing products')
    plot(px.bar(top,x=metric,y='StockCode',orientation='h',hover_data=['Product']))
    st.subheader('Product contribution')
    positive=p[p['Gross sales']>0].sort_values('Gross sales',ascending=False).copy()
    if not positive.empty:
        positive['Cumulative share']=positive['Gross sales'].cumsum()/positive['Gross sales'].sum()
        positive['Product rank']=range(1,len(positive)+1)
        plot(px.line(positive,x='Product rank',y='Cumulative share',labels={'Cumulative share':'Cumulative gross sales share'}).update_yaxes(tickformat='.0%'))
    st.caption('Stock codes may include postage or other non-merchandise entries. No categories or cost data are supplied.')
    query=st.text_input('Search product description or stock code')
    p=p[p.Product.str.contains(query,case=False,regex=False)|p.StockCode.str.contains(query,case=False,regex=False)]
    table(p);export(p,'product_analysis.csv')

elif page=='Customer analytics':
    cols=st.columns(3)
    cols[0].metric('Known customers',f"{k['Customers']:,}")
    cols[1].metric('Repeat customer rate',pct(k['Repeat rate']))
    cols[2].metric('Identified sales share',pct(k['Identified sales share']))
    r=rfm(f,end)
    st.caption('Customer IDs are required. RFM describes purchase activity during the filtered period; it does not estimate lifetime value or predict churn.')
    if r.empty:
        st.info('No identified customers in this selection.')
    else:
        l,rcol=st.columns(2)
        with l:
            st.subheader('Customer segments')
            seg=r.groupby('Segment',as_index=False).agg(Customers=('CustomerID','count'),Spend=('Monetary','sum'))
            plot(px.bar(seg,x='Customers',y='Segment',orientation='h',color='Segment').update_layout(showlegend=False))
        with rcol:
            st.subheader('Recency and purchase frequency')
            plot(px.scatter(r,x='Recency',y='Frequency',color='Segment',size='Monetary',size_max=22,hover_data=['CustomerID','Monetary'],labels={'Recency':'Days since last purchase','Frequency':'Sales invoices'}))
        st.subheader('RFM customer table')
        selected=st.multiselect('Segments',sorted(r.Segment.unique()),placeholder='All segments')
        rr=r[r.Segment.isin(selected)] if selected else r
        table(rr.sort_values('Monetary',ascending=False));export(rr,'customer_rfm.csv')

elif page=='Order analytics':
    cols=st.columns(3)
    cols[0].metric('Sales invoices',f"{k['Orders']:,}")
    cols[1].metric('Reversal value',money(k['Reversals']))
    cols[2].metric('Reversal / gross sales',pct(k['Reversal share']))
    st.caption('Reversal transactions are negative quantities or cancellation-prefixed invoices. They are not necessarily physical returns and cannot be linked reliably to original invoices.')
    rev=f[f.Type.ne('Sale')]
    if not rev.empty:
        st.subheader('Products with highest reversal value')
        g=rev.groupby(['StockCode'],as_index=False).agg(Value=('Value','sum'))
        g['Reversal value']=-g.Value
        g=g.nlargest(15,'Reversal value').sort_values('Reversal value')
        plot(px.bar(g,x='Reversal value',y='StockCode',orientation='h'))
    orders=f.groupby(['InvoiceNo','Type'],as_index=False).agg(Date=('InvoiceDate','min'),Country=('Country','first'),Value=('Value','sum'),Lines=('StockCode','size'))
    opts=st.radio('Invoice type',['All','Sale','Cancellation / reversal'],horizontal=True)
    if opts!='All':orders=orders[orders.Type.eq(opts)]
    table(orders.sort_values('Date',ascending=False));export(orders,'invoice_summary.csv')

elif page=='Sales forecast':
    st.caption('Illustrative four-week moving-average forecast of weekly gross sales. Uses complete Monday–Sunday weeks only; not a production demand model.')
    horizon=st.slider('Forecast horizon (weeks)',2,12,8)
    result=forecast(f,start,end,horizon)
    if result is None:
        st.info('Select at least 12 complete weeks for validation and forecasting.')
    else:
        cols=st.columns(3)
        cols[0].metric('Moving average MAE',money(result['mae']))
        cols[1].metric('Naive baseline MAE',money(result['baseline_mae']))
        cols[2].metric('Forecast gross sales',money(result['forecast'].sum()))
        fig=go.Figure()
        fig.add_scatter(x=result['history'].index,y=result['history'].values,name='Actual',mode='lines',line={'color':COLORS[0]})
        fig.add_scatter(x=[result['history'].index[-1],*result['forecast'].index],y=[result['history'].iloc[-1],*result['forecast'].values],name='Forecast',mode='lines+markers',line={'dash':'dash','color':COLORS[1]})
        fig.update_yaxes(title='Weekly gross sales (£)');plot(fig)
        st.write(f"Rolling one-week validation over {result['test_weeks']} weeks. Lower mean absolute error is better.")
        if result['mae']>=result['baseline_mae']:
            st.warning('The moving average did not beat the naive baseline on this selection; treat the forecast cautiously.')
        st.caption('No causal inputs, seasonality model, confidence intervals or inventory constraints. Forecasts begin after the last fully observed week.')
        out=result['forecast'].rename('Forecast gross sales').rename_axis('Week ending').reset_index()
        table(out);export(out,'weekly_forecast.csv')

else:
    st.subheader('Cleaning audit · entire source')
    table(pd.DataFrame(audit.items(),columns=['Check','Rows']))
    st.markdown('**Cleaning policy**\n- Exact duplicate rows removed (may remove legitimate repeated lines).\n- Invalid dates, missing invoice/product IDs, zero quantities and non-positive prices excluded.\n- Missing customer IDs retained for revenue, excluded from customer metrics.\n- Negative quantities or C-prefixed invoices classified as reversals.\n- Currency assumed GBP; no cost, shipping status, payment or margin fields inferred.')
    st.subheader('Filtered transaction sample')
    table(f[ ['InvoiceNo','StockCode','Description','Date','Quantity','UnitPrice','CustomerID','Country','Type','Value'] ].head(500))
    export(f,'cleaned_transactions.csv')
    st.markdown('[Dataset source: UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail)')
