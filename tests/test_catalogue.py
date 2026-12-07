import copy
import unittest
from app.catalogue import validate, query_body, index_catalogue, rollback
from scripts.lab import generate

class FakeEngine:
    def __init__(self, broken=False, count=5):
        self.calls=[]; self.broken=broken; self.count=count
    def call(self, method, path, data=None, ndjson=False):
        self.calls.append((method,path,data))
        if path.startswith('/_bulk'): return {'errors':self.broken}
        if path.endswith('/_count'): return {'count':self.count}
        if path.startswith('/_alias/'): return {'products-old':{}}
        return {}

class CatalogueTests(unittest.TestCase):
    def test_valid_data(self): self.assertEqual(len(validate(generate(1000))),1000)
    def test_no_mutation(self):
        rows=generate(3); before=copy.deepcopy(rows);validate(rows);self.assertEqual(rows,before)
    def test_duplicate(self):
        with self.assertRaises(ValueError):validate(generate(1)*2)
    def test_blank(self):
        rows=generate(1);rows[0]['title']=' '
        with self.assertRaises(ValueError):validate(rows)
    def test_invalid_price(self):
        for price in [-1,True,float('nan'),float('inf'),'free']:
            rows=generate(1);rows[0]['price_nzd']=price
            with self.assertRaises(ValueError):validate(rows)
    def test_bad_queries(self):
        for q in ['', ' ', 'a'*201, None]:
            with self.assertRaises(ValueError):query_body(q)
    def test_query_category_and_weight(self):
        q=query_body('wireless headphones','electronics')['query']['bool']
        self.assertEqual(q['filter'],[{'term':{'category':'electronics'}}])
        self.assertIn('title^3',q['must'][0]['multi_match']['fields'])
    def test_bad_release_before_write(self):
        e=FakeEngine()
        with self.assertRaises(ValueError):index_catalogue(e,generate(5),'../../evil')
        self.assertEqual(e.calls,[])
    def test_switch_after_verified_count(self):
        e=FakeEngine();index_catalogue(e,generate(5),'new')
        self.assertEqual(e.calls[-1][1],'/_aliases')
        self.assertEqual(len(e.calls[-1][2]['actions']),2)
    def test_failed_bulk_keeps_alias(self):
        e=FakeEngine(broken=True)
        with self.assertRaises(RuntimeError):index_catalogue(e,generate(5),'new')
        self.assertFalse(any(x[1]=='/_aliases' for x in e.calls))
    def test_bad_count_keeps_alias(self):
        e=FakeEngine(count=4)
        with self.assertRaises(RuntimeError):index_catalogue(e,generate(5),'new')
        self.assertFalse(any(x[1]=='/_aliases' for x in e.calls))
    def test_rollback_checks_target(self):
        e=FakeEngine(count=0)
        with self.assertRaises(ValueError):rollback(e,'products-old')
        self.assertFalse(any(x[1]=='/_aliases' for x in e.calls))

if __name__=='__main__':unittest.main()
