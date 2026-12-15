"""Construct the frozen public research extract. Requires only the Python standard library."""
import argparse
import csv
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import urllib.request
from xml.etree import ElementTree as ET
import zipfile

BASE = Path(__file__).resolve().parent
YEARS = (2022, 2023, 2024)
INDEX = 'https://www.dol.gov/agencies/ebsa/about-ebsa/our-activities/public-disclosure/foia/form-5500-datasets'
RATES = 'https://www.irs.gov/retirement-plans/monthly-yield-curve-tables'
SOURCES = {f'{p}{y}.zip': f'https://askebsa.dol.gov/FOIA%20Files/{y}/Latest/F_SCH_{p or "SB"}_{y}_Latest.zip'
           for p in ('', 'H') for y in YEARS}
SOURCES['curve.xlsx'] = 'https://www.irs.gov/pub/irs-tege/recent-corporate-bond-yield-curve-spot-rates-thru-october-2026.xlsx'

# Form line, short variable name, original column. Unneeded contact fields never enter the extract.
SB = [
    ('2a', 'market', 'CURR_VALUE_AST_01_AMT'), ('2b', 'A', 'ACTRL_VALUE_AST_AMT'),
    ('3d', 'people', 'TOT_PARTCP_CNT'), ('3d', 'T', 'TOT_FNDNG_TGT_AMT'),
    ('4', 'risk', 'PLAN_AT_RISK_IND'), ('6c', 'normal', 'TGT_NRML_COST_01_AMT'),
    ('7a', 'C7', 'CARRYOVER_PR_YR_AMT'), ('7b', 'B7', 'PRE_FNDNG_PR_YR_AMT'),
    ('8a', 'C8', 'CARRYOVER_USED_PR_YR_AMT'), ('8b', 'B8', 'PRE_FNDNG_USED_PR_YR_AMT'),
    ('10a','iC','INT_PR_YR_CARRYOVER_AMT'), ('10b','iB','INT_PR_YR_PRE_FNDNG_AMT'),
    ('10','ret','INT_PR_YR_PRCNT'),
    ('11d', 'add', 'EXCESS_CONTRIB_ADDED_AMT'),
    ('12a', 'redC', 'CARRYOVER_REDUCTION_AMT'), ('12b', 'redB', 'PRE_FNDNG_REDUCTION_AMT'),
    ('13a', 'C', 'CARRYOVER_BOY_TOT_AMT'), ('13b', 'B', 'PRE_FNDNG_BOY_TOT_AMT'),
    ('14', 'ftap', 'FNDNG_TGT_PRCNT'), ('15', 'aftap', 'ADJ_FNDNG_TGT_PRCNT'),
    ('16', 'eligible', 'PR_YR_FNDNG_PRCNT'), ('19c','contrib','CONTRIB_ALLOC_CURR_YR_AMT'),
    ('20a', 'prior_short', 'FNDNG_SHORT_IND'), ('20b', 'qpaid', 'QRTLY_INSTALL_IND'),
    ('21a', 'r1', '1ST_SEG_RATE_PRCNT'), ('21a', 'r2', '2ND_SEG_RATE_PRCNT'),
    ('21a', 'r3', '3RD_SEG_RATE_PRCNT'), ('21a', 'curve', 'YIELD_CURVE_IND'),
    ('21b', 'month', 'APPLICABLE_MONTH_CD'), ('27', 'special', 'ALT_FNDNG_RULES_CD'),
    ('31a', 'N', 'TGT_NRML_COST_02_AMT'), ('31b', 'excess', 'MIN_REQ_CONT_EXCESS_AST_AMT'),
    ('32a', 'V', 'SHORT_AMORTZ_OUTSTD_AMT'), ('32a', 'S', 'SHORT_AMORTZ_INST'),
    ('32b', 'waiverpv', 'WVRS_AMORTZ_OUTSTD_AMT'), ('32b', 'wi', 'WVRS_AMORTZ_INST'),
    ('33', 'waiver', 'WAIVED_AMT'), ('34', 'M', 'FNDNG_RQMT_TOT_AMT'),
    ('35a','u','OFFSET_CARRYOVER_AMT'), ('35b','x','OFFSET_PRE_FNDNG_AMT'),
    ('35total','O','OFFSET_BAL'), ('36','H','ADDL_CASH_TOT_AMT'),
    ('37','Y','CONTR_ALLOC_CURR_YR_02_AMT'), ('38a','totalextra','PRESENT_VAL_EXCES_CONT_AMT'),
    ('38b','extra','PORT_PREFNDNG_FNDNG_CAR_AMT'), ('39','gap','UNP_MIN_CONT_CUR_YR_TOT_AMT'),
    ('40','arrears','UNP_MIN_CONTRIB_ALL_YR_AMT'), ('41','early','AMORTZ_BASE_ELECT_IND')]
H = [('2l1','inflow','TOT_TRANSFERS_TO_AMT'), ('2l2','outflow','TOT_TRANSFERS_FROM_AMT'),
     ('5a','term','RES_TERM_PLAN_ADPT_IND')]
def csvout(p, rows):
    with p.open('w', newline='', encoding='utf-8') as f:
        csv.writer(f, lineterminator='\n').writerows(rows)

def rows(p):
    with zipfile.ZipFile(p) as z:
        names = [n for n in z.namelist() if n.lower().endswith('.csv')]
        assert len(names) == 1
        with io.TextIOWrapper(z.open(names[0]), encoding='latin1', newline='') as f:
            for row in csv.DictReader(f):
                yield row

def extract(p, y):
    count = [0]*7
    records, hkeys, plans = {}, set(), {}
    for r in rows(p/f'{y}.zip'):
        count[0] += 1
        if r['SB_PLAN_TYPE_CODE'] != '1':
            continue
        count[1] += 1
        if r['SB_PLAN_YEAR_BEGIN_DATE'] != f'{y}-01-01' or r['SB_TAX_PRD'] != f'{y}-12-31':
            continue
        count[2] += 1
        if r['SB_VALUE_DATE'] != f'{y}-01-01':
            continue
        count[3] += 1
        if int(r['SB_TOT_FNDNG_TGT_AMT'] or 0) <= 0:
            continue
        count[4] += 1
        key, ein, pn = r['ACK_ID'],r['SB_EIN'],r['SB_PN']
        if not ein.isdigit() or not pn.isdigit() or int(ein)*int(pn)==0:
            continue
        assert len(ein)==9 and len(pn)==3
        plan = sha256((ein+'-'+pn).encode('ascii')).hexdigest()[:24]
        sponsor = sha256(ein.encode('ascii')).hexdigest()[:24]
        plans[plan] = plans.get(plan,0)+1
        assert key not in records
        records[key] = [plan, sponsor, y, key]+[r['SB_'+name] for _,_,name in SB]
    records = {k:v for k,v in records.items() if plans[v[0]]==1}
    count[5] = len(records)
    for r in rows(p/f'H{y}.zip'):
        k=r['ACK_ID']
        if k in records:
            assert k not in hkeys
            hkeys.add(k)
            records[k] += [1]+[r[name] for _,_,name in H]
    count[6]=len(hkeys)
    for k in records.keys()-hkeys:
        records[k] += [0]+['']*len(H)
    return records.values(),[y]+count

def parse_yields(xlsx):
    # Decimal spot rates are quoted in percent. The January valuation uses December.
    ns='{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'
    with zipfile.ZipFile(xlsx) as z:
        strings = [''.join(t.text or '' for t in e.iter(ns+'t'))
                   for e in ET.fromstring(z.read('xl/sharedStrings.xml'))]
        cells={}
        for c in ET.fromstring(z.read('xl/worksheets/sheet1.xml')).iter(ns+'c'):
            v=c.findtext(ns+'v')
            if v is not None:
                cells[c.attrib['r']] = strings[int(v)] if c.get('t')=='s' else v
    def col(q):
        out=''
        while q:
            q,j=divmod(q-1,26)
            out=chr(65+j)+out
        return out
    out=[['valuation_year','curve_month','maturity_years','percent']]
    for y in YEARS:
        n = 5+12*(y-2008)
        assert cells[col(n)+'8']=='Dec' and int(cells[col(n-11)+'7'])==y-1
        for j in range(1,15):
            i=9+2*j
            assert float(cells['A'+str(i)]) == j
            out.append([y,str(y-1)+'-12',j,format(float(cells[col(n)+str(i)]),'.2f')])
    return out

def make(raw, out, refresh=False):
    out.mkdir(parents=True, exist_ok=True)
    manifest={}
    for name,url in SOURCES.items():
        path=raw/name
        if not path.exists():
            raise FileNotFoundError(path)
        digest=sha256(path.read_bytes()).hexdigest()
        manifest[name]=dict(url=url,bytes=path.stat().st_size,sha256=digest)
    if not refresh:
        expected=json.loads((BASE/'data'/'sources.json').read_text(encoding='utf-8'))
        if manifest != expected:
            raise ValueError('Source vintage changed. Use the bundled extract or explicitly refresh to a separate directory.')
    (out/'sources.json').write_bytes((json.dumps(manifest,indent=2,sort_keys=True)+'\n').encode())
    allrows=[]
    counts=[['form_year','raw_SB','single','calendar','jan_valuation','positive_target','unique_valid','linked_H']]
    for y in YEARS:
        rr,cc=extract(raw,y)
        print(cc,flush=True)
        allrows.extend(rr)
        counts.append(cc)
    header=['plan','sponsor','year','ack']+[r[1] for r in SB]+['hasH']+[r[1] for r in H]
    s=io.StringIO(newline='')
    w=csv.writer(s,lineterminator='\n')
    w.writerow(header)
    w.writerows(sorted(allrows))
    (out/'ledger.csv.gz').write_bytes(gzip.compress(s.getvalue().encode('ascii'),compresslevel=9,mtime=0))
    csvout(out/'flow.csv',counts)
    csvout(out/'yields.csv',parse_yields(raw/'curve.xlsx'))
    csvout(out/'dictionary.csv',[['schedule','line','variable','source']]+
           [['SB',a,b,'SB_'+c] for a,b,c in SB]+[['H',a,b,c] for a,b,c in H])

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('raw',type=Path,help='folder containing official ZIP files and IRS workbook')
    ap.add_argument('out',type=Path,help='new folder to write the extract to')
    ap.add_argument('--download',action='store_true',help='fetch missing originals from DOL and IRS')
    ap.add_argument('--refresh',action='store_true',help='accept a new source vintage')
    args=ap.parse_args()
    if args.out.resolve()==(BASE/'data').resolve():
        raise SystemExit('Choose a separate destination. Preserve the frozen research sample.')
    if args.download:
        args.raw.mkdir(exist_ok=True,parents=True)
        for name,u in SOURCES.items():
            p=args.raw/name
            if not p.exists():
                print('Fetching',name,flush=True)
                with urllib.request.urlopen(u,timeout=180) as response, p.with_suffix('.part').open('wb') as f:
                    shutil.copyfileobj(response,f)
                p.with_suffix('.part').replace(p)
    make(args.raw,args.out,args.refresh)

