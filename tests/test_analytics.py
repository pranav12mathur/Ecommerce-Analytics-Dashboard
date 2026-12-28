import unittest
import pandas as pd
from analytics import clean_data, kpis, filter_data, monthly, products, rfm, forecast

def sample():
    return pd.DataFrame([
        ['A','P1','Mug',2,'2024-01-01',10,1,'UK'],
        ['B','P1','Mug',1,'2024-01-15',10,1,'UK'],
        ['C1','P1','Mug',-1,'2024-01-16',10,1,'UK'],
        ['D','P2','Plate',1,'2024-02-01',20,None,'FR'],
        ['D','P2','Plate',1,'2024-02-01',20,None,'FR'],
        ['E','P3','Other',1,'2024-02-01',0,2,'FR'],
    ],columns=['InvoiceNo','StockCode','Description','Quantity','InvoiceDate','UnitPrice','CustomerID','Country'])

class AnalyticsTests(unittest.TestCase):
    def setUp(self):
        self.d,self.audit=clean_data(sample())
    def test_cleaning(self):
        self.assertEqual(self.audit['Exact duplicate rows'],1)
        self.assertEqual(self.audit['Invalid or non-positive-price rows'],1)
        self.assertEqual(len(self.d),4)
    def test_kpis(self):
        k=kpis(self.d)
        self.assertEqual(k['Gross sales'],50)
        self.assertEqual(k['Net revenue'],40)
        self.assertEqual(k['Orders'],3)
        self.assertAlmostEqual(k['AOV'],50/3)
        self.assertEqual(k['Customers'],1)
        self.assertEqual(k['Repeat rate'],1)
    def test_filters_and_month(self):
        f=filter_data(self.d,'2024-01-01','2024-01-31',['UK'])
        self.assertEqual(kpis(f)['Net revenue'],20)
        m=monthly(self.d,'2024-01-01','2024-03-31')
        self.assertEqual(m['Net revenue'].tolist(),[20,20,0])
        self.assertEqual(m.Orders.tolist(),[2,1,0])
    def test_products_rfm(self):
        p=products(self.d).set_index('StockCode')
        self.assertEqual(p.loc['P1','Gross sales'],30)
        self.assertEqual(p.loc['P1','Net revenue'],20)
        r=rfm(self.d,'2024-02-01')
        self.assertEqual(len(r),1)
        self.assertEqual(r.iloc[0].Frequency,2)
        self.assertEqual(r.iloc[0].Monetary,30)
        self.assertEqual(r.iloc[0].Recency,18)
    def test_forecast(self):
        self.assertIsNone(forecast(self.d,'2024-01-01','2024-02-01'))
        d=self.d.iloc[[0]].copy()
        rows=pd.concat([d.assign(Date=pd.Timestamp('2024-01-01')+pd.Timedelta(weeks=i)) for i in range(20)])
        result=forecast(rows,'2024-01-01','2024-05-19',4)
        self.assertEqual(result['forecast'].tolist(),[20]*4)
        self.assertEqual(result['mae'],0)
    def test_empty(self):
        self.assertEqual(kpis(self.d.iloc[:0])['Gross sales'],0)
        self.assertTrue(rfm(self.d.iloc[:0],'2024-02-01').empty)
        self.assertEqual(monthly(self.d.iloc[:0],'2024-01-01','2024-02-01')['Net revenue'].tolist(),[0,0])

if __name__=='__main__':
    unittest.main()
