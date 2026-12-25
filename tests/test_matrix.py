import json
from pathlib import Path
import tempfile
import unittest
from matrix import extract,fields,build,csv_value
ROOT=Path(__file__).parent.parent
def page(html):return dict(text=html,source_url='https://specs.example.test/a',captured_at='2026-12-25T00:00:00Z')
def product(identity='P1',value='420',unit='g'):
    return f'<article class="product" data-product-id="{identity}"><h1>Sample</h1><div data-spec="mass"><dd data-unit="{unit}">{value}</dd></div></article>'

class MatrixTests(unittest.TestCase):
    def setUp(self):self.definitions=fields(ROOT/'fields.json')
    def test_explicit_identity(self):self.assertEqual(extract(page(product('001')),self.definitions)['product_id'],'001')
    def test_valueless_identity_rejected(self):
        with self.assertRaisesRegex(ValueError,'explicit_product_id'):extract(page(product().replace('data-product-id="P1"','data-product-id')),self.definitions)
    def test_multiple_product_roots_rejected(self):
        with self.assertRaisesRegex(ValueError,'one_product_root'):extract(page(product()+product()),self.definitions)
    def test_units_and_values_stay_literal(self):
        result=extract(page(product(value='0.42',unit='kg')),self.definitions)
        self.assertEqual((result['values'][0]['value_raw'],result['values'][0]['unit_raw']),('0.42','kg'))
    def test_duplicate_field_is_ambiguous(self):
        html=product().replace('</article>','<div data-spec="mass"><dd data-unit="g">420</dd></div></article>')
        values=extract(page(html),self.definitions)['values'];self.assertTrue(values);self.assertTrue(all(not v['shape_ok'] for v in values))
    def test_missing_unit_not_inferred(self):
        result=extract(page(product().replace(' data-unit="g"','')),self.definitions)
        self.assertIsNone(result['values'][0]['unit_raw']);self.assertFalse(result['values'][0]['shape_ok'])
    def test_formula_prefix(self):self.assertEqual(csv_value(' =1+1'),"' =1+1")
    def test_duplicate_field_definitions_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'fields.json';path.write_text(json.dumps([self.definitions[0],self.definitions[0]]))
            with self.assertRaises(ValueError):fields(path)
    def test_demo_conflict_and_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'out';report=build(ROOT/'fixtures/pages.json',ROOT/'fields.json',out)
            self.assertEqual(report['products'],2);self.assertEqual(report['field_statuses'],{'conflict':1,'agreed':4,'missing':1})
            matrix=json.loads((out/'matrix.json').read_text());mass=matrix[0]['fields'][0]
            self.assertNotIn('value_raw',mass);self.assertEqual(len(mass['candidates']),2)
    def test_output_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)/'out';out.mkdir();(out/'keep').write_text('original')
            with self.assertRaises(FileExistsError):build(ROOT/'fixtures/pages.json',ROOT/'fields.json',out)
            self.assertEqual((out/'keep').read_text(),'original')
if __name__=='__main__':unittest.main()
