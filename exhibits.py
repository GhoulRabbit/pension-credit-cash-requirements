"""Build PDF tables from the frozen-sample results."""
import csv,sys
from pathlib import Path
p=Path(sys.argv[1] if len(sys.argv)>1 else Path(__file__).parent)
def rows(k):
    with (p/'results'/(k+'.csv')).open(encoding='utf-8') as f:return list(csv.DictReader(f))
def m(x):return f'{float(x)/1e6:,.2f}'
def table(name,a):
    return '\\newcommand{\\'+name+'}{%\n'+'\n'.join(' & '.join(x)+r' \\' for x in a)+'\n}\n'
g={r['group']:r for r in rows('groups')}
x=g['primary']
out=table('Annual',[[r['year'],{'users':'All users','exposed':'Exposed','other':'Others'}[r['group']],r['n']]+[m(r[q]) for q in ('elected','over','delta','relief')] for r in rows('annual_totals') if r['group']!='broad'])
out+=table('Matched',[[name,m(x[k+'23']),m(x[k+'24']),m(float(x[k+'24'])-float(x[k+'23']))] for k,name in zip('elected over effective delta no_use actual_floor relief'.split(),['Credit elected','Excess over requirement','Effective offset','Change in charge','Floor without credits','Floor with credits','Reduction in floor'])])
out+=table('Screens',[[name,g[k]['n'],g[k]['down'],g[k]['agree'],m(g[k]['delta23']),m(g[k]['delta24'])] for k,name in zip('primary all_reset reported_H no_carry pv_match no_over segment_both asset_market stable error_2 error_10 error_100 omit_5_face omit_5_change'.split(),['Main panel','Before H screens','Line 36 reported','No carryover','PV reconciles','No excess election','Segment rates','Market assets cover target','Stable size','Error up to two dollars','Error up to ten dollars','Error up to 100 dollars','Omit top five by face','Omit top five by change'])])
out+=table('Spreads',[[f"{100*float(r['spread']):.0f}",r['retained'],r['positive']]+[m(r[k]) for k in ('benefit01','benefit11','j','joint')] for r in rows('scenarios')])
out+=table('Parts',[[n,m(r['dollars'])] for n,r in zip(['Change in target','Decrease in actuarial assets','Prior use of credits','Return on remaining credits','New credits','Credit reductions','Ledger residual','Aging and repricing'],rows('decomposition'))])
(p/'exhibits.tex').write_bytes(out.encode('ascii'))

