from engine import *
def run():
    book=Book(); rows,metrics=book.portfolio();lookup={r['bond_id']:r for r in rows};scenarios=read('interest_rate_scenarios').set_index('scenario_id');results=[]
    for r in read('validation_cases').to_dict('records'):
        x=json.loads(r['inputs_json']);cat=r['category'];expected=r['expected_result'];tol=r['absolute_tolerance'];error=r['expected_error_condition'];actual=None;ok=False
        try:
            if cat in ['nominal yield pricing','yield recovery','Macaulay duration','modified duration','convexity','cashflow principal','Z-spread recovery','accrued interest','effective duration','DV01']:
                b=lookup[x['bond_id']]
                actual={'nominal yield pricing':yield_price(b['t'],b['cashflow'],b['coupon_frequency'],b['ytm']),'yield recovery':b['ytm'],'Macaulay duration':b['mac'],'modified duration':b['modified'],'convexity':b['yield_convexity'],'cashflow principal':sum(b['principal']),'Z-spread recovery':b['z'],'accrued interest':b['accrued'],'effective duration':b['duration'],'DV01':b['position_dv01']}[cat]
            elif cat=='bootstrap':actual=book.ds[int(x['maturity']*2)-1]
            elif cat=='forward rate':actual=forward(float(df_curve(book.ds,x['t1'])),float(df_curve(book.ds,x['t2'])),x['t1'],x['t2'])
            elif cat=='portfolio stress':
                s=scenarios.loc[x['scenario_id']];actual=sum(z['full'] for z in book.stress([s[f'key_{k:g}y_bp'] for k in KNOTS],s.corporate_z_spread_shock_bp))
            elif cat=='portfolio weight':actual=sum(b['weight'] for b in rows)
            elif cat=='portfolio duration':actual=metrics['duration']
            elif cat in ('zero yield','negative yield'):actual=yield_price([x['years']],[x['face']],1,x['yield_rate'])
            elif cat=='invalid yield':actual=yield_price([1],[100],x['frequency'],x['yield_rate'])
            elif cat=='invalid maturity':maturity([x['years']])
            elif cat=='invalid price':target(x['dirty_price'])
            elif cat=='invalid frequency':freq(x['frequency'])
            elif cat=='invalid discount factor':actual=forward(x['D1'],x['D2'],x['t1'],x['t2'])
            elif cat=='invalid forward interval':actual=forward(1,.95,x['t1'],x['t2'])
            ok=actual is not None and pd.isna(error) and abs(actual-expected)<=tol
        except ValueError as e:actual=str(e);ok=actual==error
        results.append(dict(test_id=r['test_id'],category=cat,expected=expected,actual=actual,tolerance=tol,error_condition=error,status='PASS' if ok else 'FAIL'))
    return pd.DataFrame(results)
if __name__=='__main__':
    v=run();v.to_csv('validation_results.csv',index=False);print(v.status.value_counts());print(v[v.status=='FAIL'].to_string(index=False))
