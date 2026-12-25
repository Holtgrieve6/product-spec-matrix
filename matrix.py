#!/usr/bin/env python3
"""Join explicit product identities while retaining raw values, units and conflicts."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
from bs4 import BeautifulSoup
from observations import load


def fields(path):
    result=json.loads(Path(path).read_text())
    if not isinstance(result,list) or not 1<=len(result)<=20:raise ValueError('provide1to20 field definitions')
    keys=set()
    for field in result:
        key=field.get('key')
        if not isinstance(key,str) or not re.fullmatch('[a-z][a-z0-9_]{0,39}',key) or key in keys:raise ValueError('field keys must be distinct simple identifiers')
        if not isinstance(field.get('unit'),str) or not isinstance(field.get('label'),str):raise ValueError('field unit and label must be strings')
        keys.add(key)
    return result


def extract(page,definitions):
    soup=BeautifulSoup(page['text'],'html.parser');roots=soup.select('article.product')
    if len(roots)!=1:raise ValueError('one_product_root_required')
    product=roots[0];identity=(product.get('data-product-id') or '').strip()
    if not identity or len(identity)>100:raise ValueError('explicit_product_id_required')
    titles=product.select('h1')
    title=titles[0].get_text(' ',strip=True) if len(titles)==1 else None
    values=[];issues=[]
    for definition in definitions:
        nodes=product.select('[data-spec="'+definition['key']+'"]')
        if len(nodes)>20:raise ValueError('too_many_field_occurrences')
        if len(nodes)>1:issues.append(dict(field=definition['key'],reason='duplicate_field_in_page'))
        for node in nodes:
            cells=node.select('dd')
            raw=cells[0].get_text(' ',strip=True) if len(cells)==1 else ''
            unit=cells[0].get('data-unit') if len(cells)==1 else None
            values.append(dict(field=definition['key'],value_raw=raw,unit_raw=unit,
                shape_ok=len(nodes)==1 and len(cells)==1 and bool(raw) and isinstance(unit,str),
                source_url=page['source_url'],captured_at=page['captured_at']))
    return dict(product_id=identity,title_declared=title,source_url=page['source_url'],values=values,issues=issues)


def csv_value(value):
    text=str(value)
    return "'"+text if text.lstrip(' \t\r\n').startswith(tuple('=+-@＝＋－＠')) or text.startswith(('\t','\r','\n')) else text


def build(manifest,field_path,out):
    definitions=fields(field_path);mode,pages,issues=load(manifest,'html');products={}
    for page in pages:
        try:record=extract(page,definitions)
        except ValueError as error:issues.append(dict(source_url=page['source_url'],reason=str(error)));continue
        products.setdefault(record['product_id'],[]).append(record)
    matrix=[]
    for identity,sources in sorted(products.items()):
        columns=[]
        for definition in definitions:
            candidates=[item for source in sources for item in source['values'] if item['field']==definition['key']]
            distinct={(item['value_raw'],item['unit_raw']) for item in candidates}
            if not candidates:state='missing'
            elif any(not item['shape_ok'] for item in candidates):state='ambiguous_markup'
            elif len(distinct)>1:state='conflict'
            elif candidates[0]['unit_raw']!=definition['unit']:state='unit_review'
            else:state='agreed'
            column=dict(field=definition['key'],label=definition['label'],expected_unit=definition['unit'],status=state,candidates=candidates)
            if state=='agreed':column.update(value_raw=candidates[0]['value_raw'],unit_raw=candidates[0]['unit_raw'])
            columns.append(column)
        matrix.append(dict(product_id=identity,declared_titles=[s['title_declared'] for s in sources],source_urls=[s['source_url'] for s in sources],fields=columns))
    counts=dict(Counter(field['status'] for product in matrix for field in product['fields']))
    report=dict(mode=mode,products=len(matrix),field_statuses=counts,page_review_records=len(issues),comparison='Literal value/unit agreement only; no automatic unit conversion or purchasing recommendation.')
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    for name,value in [('matrix.json',matrix),('review.json',issues),('report.json',report)]:
        (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    with (out/'matrix.csv').open('w',encoding='utf-8',newline='') as stream:
        writer=csv.writer(stream);writer.writerow(['product_id','field','status','agreed_value','unit','observations'])
        for product in matrix:
            for field in product['fields']:writer.writerow([csv_value(v) for v in [product['product_id'],field['field'],field['status'],field.get('value_raw',''),field.get('unit_raw',''),len(field['candidates'])]])
    lines=['# Product specification matrix','',f"Products: {len(matrix)}. Page review records: {len(issues)}.",'','| Product | Field | State | Observations |','|---|---|---|---|']
    for product in matrix:
        identity=product['product_id'].replace('|','&#124;').replace('\n',' ')
        for field in product['fields']:lines.append(f"| {identity} | {field['field']} | {field['status']} | {len(field['candidates'])} |")
    lines+=['','matrix.json retains every raw candidate and source. No unit conversions or silent winner selection were performed.']
    (out/'matrix.md').write_text('\n'.join(lines)+'\n',encoding='utf-8');return report


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    for name in ('demo','build'):
        p=sub.add_parser(name);p.add_argument('--out',type=Path,required=True)
        if name=='build':p.add_argument('--manifest',type=Path,required=True);p.add_argument('--fields',type=Path,required=True)
    args=parser.parse_args();root=Path(__file__).parent
    try:result=build(root/'fixtures/pages.json' if args.command=='demo' else args.manifest,root/'fields.json' if args.command=='demo' else args.fields,args.out)
    except (OSError,ValueError,TypeError,KeyError) as error:parser.exit(1,str(error)+'\n')
    print(json.dumps(result));return 0 if args.command=='demo' else (2 if result['page_review_records'] or any(k!='agreed' for k in result['field_statuses']) else 0)
if __name__=='__main__':raise SystemExit(main())
