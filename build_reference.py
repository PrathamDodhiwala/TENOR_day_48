from pathlib import Path
import numpy as np, pandas as pd, json, math
from scipy.optimize import brentq, least_squares
from scipy.interpolate import CubicSpline
P=Path(__file__).resolve().parent
rng=np.random.default_rng(48)
asof=pd.Timestamp('2026-12-17')
knots=np.array([.5,2,5,10,20,30])
times=np.arange(.5,30.01,.5)
def ns(t,b0,b1,b2,tau):
 t=np.asarray(t,float); x=np.maximum(t/tau,1e-12); a=-np.expm1(-x)/x
 return b0+b1*a+b2*(a-np.exp(-x))
def nss(t,b0,b1,b2,b3,t1,t2):
 t=np.asarray(t,float); x=np.maximum(t/t2,1e-12); a=-np.expm1(-x)/x
 return ns(t,b0,b1,b2,t1)+b3*(a-np.exp(-x))
truth=nss(times,.068,-.015,.012,-.007,1.8,7)
D=np.exp(-truth*times)
par=2*(1-D)/np.cumsum(D)
boot=[]
for c in par: boot.append((1-c/2*sum(boot))/(1+c/2))
boot=np.array(boot); assert min(boot)>0
def base_df(t):
 t=np.asarray(t); return np.exp(np.interp(t,np.r_[0,times],np.r_[0,np.log(boot)]))
def spot(t): return -np.log(base_df(t))/np.maximum(t,1e-12)
def hat(t,i):
 y=np.zeros(len(knots));y[i]=1;return np.interp(t,knots,y)
def curve_df(t,shock=None):
 t=np.asarray(t); h=0 if shock is None else np.interp(t,knots,shock)
 return base_df(t)*np.exp(-h*t)
def fit_model(fn,starts,lo,hi):
 return min([least_squares(lambda x: fn(times,*x)-truth,x,bounds=(lo,hi),xtol=1e-13,ftol=1e-13,gtol=1e-13,max_nfev=2000) for x in starts],key=lambda x:np.sum(x.fun**2))
nsfit=fit_model(ns,[[.07,-.02,.01,v] for v in [1,3,8]],[-.2,-.2,-.2,.05],[.3,.3,.3,50])
nssfit=fit_model(nss,[[.07,-.02,.01,-.005,a,b] for a,b in [(1,5),(2,8),(4,12)]],[-.2,-.2,-.2,-.2,.05,.05],[.3,.3,.3,.3,50,50])
data={}
def save(name,rows):
 df=pd.DataFrame(rows); data[name]=df; df.to_csv(P/(name+'.csv'),index=False,float_format='%.12g'); return df
save('yield_curve_inputs',[dict(curve_id='GOVT_INR_SYN',valuation_date=asof.date(),maturity_years=t,instrument_type='synthetic par coupon bond',coupon_frequency=2,face=100,dirty_price=100,par_yield=c,source_classification='synthetic model input') for t,c in zip(times,par)])
save('expected_discount_factors',[dict(maturity_years=t,discount_factor=d,continuous_spot_rate=-math.log(d)/t,par_yield=c,source_discount_factor=s,bootstrap_residual=d-s) for t,d,c,s in zip(times,boot,par,D)])
save('expected_forward_rates',[dict(start_years=a,end_years=b,continuous_forward=math.log(da/db)/(b-a),effective_annual_forward=(da/db)**(1/(b-a))-1,semiannual_par_yield=c) for a,b,da,db,c in zip(np.r_[0,times[:-1]],times,np.r_[1,boot[:-1]],boot,par)])
save('curve_fit_parameters',[dict(model='Nelson-Siegel',beta0=nsfit.x[0],beta1=nsfit.x[1],beta2=nsfit.x[2],beta3=None,tau1=nsfit.x[3],tau2=None,rmse_bp=np.sqrt(np.mean(nsfit.fun**2))*1e4,optimizer_success=bool(nsfit.success)),dict(model='Nelson-Siegel-Svensson',beta0=nssfit.x[0],beta1=nssfit.x[1],beta2=nssfit.x[2],beta3=nssfit.x[3],tau1=nssfit.x[4],tau2=nssfit.x[5],rmse_bp=np.sqrt(np.mean(nssfit.fun**2))*1e4,optimizer_success=bool(nssfit.success))])
save('curve_fitted_values',[dict(maturity_years=t,input_spot=s,ns_fitted=ns(t,*nsfit.x),nss_fitted=nss(t,*nssfit.x)) for t,s in zip(times,truth)])
cs=CubicSpline(times,truth,bc_type='natural')
save('curve_interpolation_examples',[dict(maturity_years=t,linear_spot=np.interp(t,times,truth),natural_cubic_spot=cs(t),log_discount_spot=spot(t),classification='interpolated') for t in [0.75,1.25,2.75,7.25,12.75,24.75]])
save('curve_shapes',[dict(shape=s,maturity_years=t,spot_rate=r) for s in ['normal','flat','inverted'] for t,r in zip(knots, {'normal':spot(knots),'flat':np.full(6,.06),'inverted':.075-.002*np.sqrt(knots)}[s])])
save('historical_yield_curves',[dict(valuation_date=d.date(),maturity_years=t,continuous_spot_rate=float(spot(t)+.003*np.sin(i/4)+.001*np.cos(i/6)*np.exp(-t/5)),source_classification='synthetic historical scenarios') for i,d in enumerate(pd.date_range('2025-01-17',periods=24,freq=pd.DateOffset(months=1))) for t in knots])
master=[]; cash=[]; market=[]; price=[]; yields=[]; dur=[]; conv=[]; dv=[]; krd=[]; credit=[]; portfolio=[]; registry={}
corpsectors=['Financials','Technology','Manufacturing','Energy','Consumer','Healthcare','Infrastructure']
ratings=['AAA','AA','A','BBB']
for i in range(60):
 bid=f'TN{i+1:03d}'; govt=i%3==0; freq=[1,2,4][i%3] if not govt else [1,2,4][(i//3)%3]
 kind='zero' if i%7==0 else 'floating' if i%8==0 else 'amortising' if i%11==0 else 'callable' if i%13==0 else 'fixed'
 if kind=='zero': freq=1
 if kind=='floating': freq=4
 if kind=='callable' and govt: kind='fixed'
 step=12//freq; n=int([2,3,4,5,7,10,15,20,25,30][(i*7)%10]*freq)
 elapsed=1 if i%4==1 and step>1 and kind!='zero' else 0
 last=asof-pd.DateOffset(months=elapsed)
 tt=np.array([(step*j-elapsed)/12 for j in range(1,n+1)])
 starts=np.r_[0,tt[:-1]]; accrual=1/freq
 face=100; rating='SOV' if govt else ratings[(i//2)%4]; z=0 if govt else dict(AAA=.004,AA=.008,A=.015,BBB=.025)[rating]+(i%5)*.0003
 coupon=0 if kind=='zero' else .045+(i%9)*.005; margin=.004+(i%4)*.002 if kind=='floating' else 0
 principal=np.full(n,face/n) if kind=='amortising' else np.r_[np.zeros(n-1),face]
 outstanding=face-np.r_[0,np.cumsum(principal[:-1])]
 # First floating fixing set on settlement using base interval; no reset under stress thereafter until next coupon.
 fixing=(float(base_df(tt[0]))**(-1)-1)/tt[0]+margin if kind=='floating' else coupon
 def cfs(shock=None):
  if kind=='floating':
   df0=curve_df(starts,shock); df1=curve_df(tt,shock)
   rates=(df0/df1-1)/(tt-starts)+margin; rates[0]=fixing
  else: rates=np.full(n,coupon)
  return outstanding*rates/freq+principal, outstanding*rates/freq
 flows,coupons=cfs(); ai=outstanding[0]*fixing/freq*elapsed/step if kind!='zero' else 0
 # Capture loop locals into immutable function.
 def repricer(tt=tt,starts=starts,kind=kind,fixing=fixing,margin=margin,freq=freq,outstanding=outstanding,principal=principal,coupon=coupon,z=z):
  def f(shock=None,spread_shock=0):
   if kind=='floating':
    rates=(curve_df(starts,shock)/curve_df(tt,shock)-1)/(tt-starts)+margin; rates[0]=fixing
   else: rates=np.full(len(tt),coupon)
   cf=outstanding*rates/freq+principal
   return float(np.dot(cf,curve_df(tt,shock)*np.exp(-(z+spread_shock)*tt)))
  return f
 reprice=repricer(); dirty=reprice();clean=dirty-ai
 def yield_price(y,t=tt,cf=flows,f=freq):
  if 1+y/f<=0: raise ValueError('invalid yield domain')
  return float(np.dot(cf,np.exp(-f*t*np.log1p(y/f))))
 def solve(t,cf,target,f):
  return brentq(lambda y:float(np.dot(cf,np.exp(np.clip(-f*t*np.log1p(y/f),-745,700))))-target,-f+.0001,10,xtol=1e-13)
 y=solve(tt,flows,dirty,freq); yp=yield_price(y)
 pv=flows/(1+y/freq)**(freq*tt)
 mac=float(np.dot(tt,pv)/dirty); mod=mac/(1+y/freq)
 cx=float(np.dot(tt*(tt+1/freq),pv)/dirty/(1+y/freq)**2)
 bp=.0001; up=reprice(np.full(6,bp));down=reprice(np.full(6,-bp)); eff=(down-up)/(2*dirty*bp); ec=(down+up-2*dirty)/(dirty*bp**2)
 krs=[(reprice(-bp*np.eye(6)[k])-reprice(bp*np.eye(6)[k]))/(2*dirty*bp) for k in range(6)]
 spread_dv=(reprice(None,-bp)-reprice(None,bp))/2
 ytc=None; call_t=None
 if kind=='callable':
  j=n//2; call_t=tt[j-1]; cf=flows[:j].copy(); cf[-1]+=face
  ytc=solve(tt[:j],cf,dirty,freq)
 ytw=min(y,ytc) if ytc is not None else y
 recovered=brentq(lambda s:np.dot(flows,base_df(tt)*np.exp(-s*tt))-dirty,-.5,.5,xtol=1e-14)
 units=int(rng.integers(700,2500)); issuer='Synthetic Treasury' if govt else f'Synthetic {corpsectors[i%7]} Issuer {i%5+1}'
 sector='Government' if govt else corpsectors[i%7]
 maturity=(last+pd.DateOffset(months=step*n)).date()
 master.append(dict(bond_id=bid,issuer=issuer,sector=sector,rating=rating,issuer_type='government' if govt else 'corporate',bond_type=kind,currency='INR',valuation_date=asof.date(),last_coupon_date=last.date(),maturity_date=maturity,face_value=face,coupon_rate=coupon if kind!='floating' else fixing,coupon_frequency=freq,day_count='30/360 same-day months',maturity_years=tt[-1],accrued_fraction=elapsed/step,floating_margin=margin,first_coupon_fixing=fixing,call_years=call_t,call_price=100 if call_t is not None else None,source_classification='synthetic'))
 for j,(t,c,p,o,cf) in enumerate(zip(tt,coupons,principal,outstanding,flows),1):
  cash.append(dict(bond_id=bid,cashflow_no=j,payment_date=(last+pd.DateOffset(months=step*j)).date(),time_years=t,opening_principal=o,coupon_cashflow=c,principal_cashflow=p,total_cashflow=cf,government_df=base_df(t),spread_df=np.exp(-z*t),present_value=cf*base_df(t)*np.exp(-z*t),cashflow_classification='projected' if kind=='floating' else 'contractual'))
 market.append(dict(bond_id=bid,valuation_date=asof.date(),clean_price=clean,accrued_interest=ai,dirty_price=dirty,source_classification='synthetic curve-derived price'))
 price.append(dict(bond_id=bid,bond_type=kind,clean_price=clean,accrued_interest=ai,dirty_price=dirty,yield_price_reconciliation=yp-dirty))
 yields.append(dict(bond_id=bid,current_yield=(coupons[0]*freq/clean),ytm_nominal=y,effective_annual_yield=(1+y/freq)**freq-1,ytc_nominal=ytc,ytw_nominal=ytw,call_years=call_t,interpretation='projected IRR' if kind=='floating' else 'scheduled cashflow IRR'))
 dur.append(dict(bond_id=bid,macaulay_duration=mac,modified_duration=mod,effective_duration=eff,dollar_duration_per_unit=dirty*eff,key_rate_sum=sum(krs)))
 conv.append(dict(bond_id=bid,yield_convexity=cx,effective_curve_convexity=ec,price_up_1bp=up,price_down_1bp=down))
 dv.append(dict(bond_id=bid,dv01_per_100_face=(down-up)/2,position_dv01=(down-up)/2*units,credit_spread_dv01_per_unit=spread_dv,ytm_dv01_analytic=mod*dirty*bp))
 for k,v in zip(knots,krs):krd.append(dict(bond_id=bid,key_maturity_years=k,key_rate_duration=v,key_rate_dv01=dirty*v*bp))
 gov_y=solve(tt,flows,float(np.dot(flows,base_df(tt))),freq)
 credit.append(dict(bond_id=bid,rating=rating,input_z_spread_decimal=z,recovered_z_spread_decimal=recovered,z_spread_bp=recovered*1e4,matched_cashflow_government_ytm=gov_y,benchmark_ytm_spread_bp=(y-gov_y)*1e4,oas_status='pending embedded option model' if kind=='callable' else 'not calculated'))
 portfolio.append(dict(bond_id=bid,issuer=issuer,sector=sector,rating=rating,bond_type=kind,maturity_years=tt[-1],units=units,face_exposure=face*units,dirty_price=dirty,market_value=dirty*units,ytm_nominal=y,effective_duration=eff,effective_convexity=ec,position_dv01=(down-up)/2*units))
 registry[bid]=(reprice,dirty,units,y,mac,mod,cx,eff,tt,flows,freq,z,ai)
for name,rows in [('bond_master',master),('bond_cashflows',cash),('bond_market_prices',market),('expected_bond_prices',price),('expected_yield_results',yields),('expected_duration_results',dur),('expected_convexity_results',conv),('expected_dv01_results',dv),('expected_key_rate_duration',krd),('credit_spreads',credit)]: save(name,rows)
pf=pd.DataFrame(portfolio); total=pf.market_value.sum();pf['weight']=pf.market_value/total
save('fixed_income_portfolio',pf); wm=lambda c:float(np.dot(pf.weight,pf[c]))
metrics=dict(bond_count=len(pf),market_value_inr=total,weighted_nominal_ytm=wm('ytm_nominal'),effective_duration=wm('effective_duration'),effective_convexity=wm('effective_convexity'),portfolio_dv01_inr=pf.position_dv01.sum(),government_weight=pf.loc[pf.sector=='Government','weight'].sum(),corporate_weight=pf.loc[pf.sector!='Government','weight'].sum())
save('expected_portfolio_metrics',[dict(metric=k,value=v) for k,v in metrics.items()])
pf['maturity_bucket']=pd.cut(pf.maturity_years,[0,3,7,12,30],labels=['0-3Y','3-7Y','7-12Y','12-30Y'],include_lowest=True)
save('portfolio_concentrations',[dict(dimension=c,bucket=str(k),market_value_inr=g.market_value.sum(),weight=g.weight.sum(),dv01_inr=g.position_dv01.sum()) for c in ['sector','issuer','rating','maturity_bucket'] for k,g in pf.groupby(c,observed=True)])
scens=[('Base',[0]*6,0),('Parallel +100bp',[100]*6,0),('Parallel -100bp',[-100]*6,0),('Parallel +200bp',[200]*6,0),('Parallel -200bp',[-200]*6,0),('Steepener',[-50,-30,0,50,80,100],0),('Flattener',[100,80,40,0,-30,-50],0),('Short end +150bp',[150,100,30,0,0,0],0),('Long end +150bp',[0,0,25,75,125,150],0),('Credit +150bp',[0]*6,150),('Credit -50bp',[0]*6,-50),('Combined adverse',[75,100,125,150,175,200],200),('Negative rate illustration',[-700]*6,0)]
save('interest_rate_scenarios',[dict(scenario_id=f'S{i:02d}',scenario_name=name,**{f'key_{k:g}y_bp':v for k,v in zip(knots,h)},corporate_z_spread_shock_bp=z,classification='hypothetical') for i,(name,h,z) in enumerate(scens)])
st=[]
for i,(name,h,zshock) in enumerate(scens):
 h=np.array(h)*1e-4
 for b,(reprice,d,u,*_) in registry.items():
  z=zshock*1e-4 if master[int(b[2:])-1]['issuer_type']=='corporate' else 0
  f=lambda a:reprice(a*h,a*z)
  e=.001; p0=f(0);p1=f(1); pu=f(e);pdn=f(-e)
  a=(pu-pdn)/(2*e);b2=(pu+pdn-2*p0)/e**2/2
  st.append(dict(scenario_id=f'S{i:02d}',bond_id=b,base_dirty=d,stressed_dirty=p1,position_base_value=d*u,position_stressed_value=p1*u,full_repricing_pnl=(p1-d)*u,duration_only_pnl=a*u,duration_convexity_pnl=(a+b2)*u,duration_error=(a-(p1-d))*u,duration_convexity_error=(a+b2-(p1-d))*u))
stress=save('expected_stress_results',st)
summary=stress.groupby('scenario_id',sort=False)[['position_base_value','position_stressed_value','full_repricing_pnl','duration_only_pnl','duration_convexity_pnl','duration_error','duration_convexity_error']].sum().reset_index()
summary['scenario_name']=[x[0] for x in scens];summary['return_pct']=summary.full_repricing_pnl/total
save('expected_portfolio_stress',summary)
# Identical initial PV for strategy comparisons; zero cashflows precisely defined.
liab_t=5; liab=1_000_000; lpv=liab*base_df(liab_t)
strategies={'bullet':[(5,1)],'barbell':[(2,.625),(10,.375)],'ladder':[(1,.2),(3,.2),(5,.2),(7,.2),(9,.2)],'cashflow matched':[(5,1)]}
strat=[]
for name,legs in strategies.items():
 for i,(sn,h,z) in enumerate(scens[:9]):
  h=np.array(h)*1e-4
  val=sum(lpv*w*curve_df(t,h)/base_df(t) for t,w in legs)
  lv=liab*curve_df(5,h)
  strat.append(dict(strategy=name,scenario_id=f'S{i:02d}',asset_initial_pv=lpv,liability_initial_pv=lpv,asset_duration=sum(t*w for t,w in legs),asset_convexity=sum(t*t*w for t,w in legs),asset_stressed_pv=val,liability_stressed_pv=lv,surplus=val-lv,legs_json=json.dumps(legs)))
save('portfolio_immunisation',strat)
save('special_bond_examples',[dict(example='inflation-linked indexed principal',face=100,annual_coupon=.02,index_ratio=1.08,output=108,formula='face * index_ratio',note='simplified no lag/floor'),dict(example='inflation-linked annual coupon',face=100,annual_coupon=.02,index_ratio=1.08,output=2.16,formula='face * index_ratio * coupon',note='simplified no lag/floor'),dict(example='zero coupon at 0% yield',face=100,annual_coupon=0,index_ratio=None,output=100,formula='100/(1+0)^5',note='5 years'),dict(example='negative yield zero coupon',face=100,annual_coupon=0,index_ratio=None,output=100/.99**5,formula='100/(1-0.01)^5',note='annual compounding')])
# Test vectors: complete cashflow inputs for every independent reproduction; app fields deliberately blank.
tests=[]
def test(category,inputs,formula,expected,tol=1e-8,error=''):
 tests.append(dict(test_id=f'VAL{len(tests)+1:04d}',category=category,inputs_json=json.dumps(inputs,separators=(',',':')),financial_formula=formula,expected_result=expected,absolute_tolerance=tol,expected_error_condition=error,application_actual_result='',application_pass_fail=''))
for bid,(reprice,d,u,y,mac,mod,cx,eff,t,cf,f,z,ai) in registry.items():
 inp=dict(bond_id=bid,t=t.tolist(),cashflows=cf.tolist(),frequency=f,ytm=y,dirty=d)
 test('nominal yield pricing',inp,'sum(CF/(1+y/f)^(f*t))',d,1e-7)
 test('yield recovery',inp,'solve price(y)-dirty=0',y,1e-9)
 test('Macaulay duration',inp,'sum(t*PV)/dirty',mac,1e-8)
 test('modified duration',inp,'Macaulay/(1+y/f)',mod,1e-8)
 test('convexity',inp,'sum(PV*t*(t+1/f))/(dirty*(1+y/f)^2)',cx,1e-7)
 test('cashflow principal',dict(bond_id=bid,principal=[r['principal_cashflow'] for r in cash if r['bond_id']==bid]),'sum principal',100,1e-8)
 test('Z-spread recovery',{**inp,'government_discount_factors':base_df(t).tolist()},'solve sum(CF*D*exp(-z*t))-dirty=0',z,1e-9)
 test('accrued interest',dict(bond_id=bid,coupon=next(x['coupon_cashflow'] for x in cash if x['bond_id']==bid),elapsed_fraction=master[int(bid[2:])-1]['accrued_fraction']),'coupon*elapsed_fraction',ai)
 test('effective duration',dict(bond_id=bid,price_down=reprice(np.full(6,-.0001)),price_up=reprice(np.full(6,.0001)),price_base=d,bump=.0001),'(Pdown-Pup)/(2*P0*bump)',eff,1e-8)
 test('DV01',dict(bond_id=bid,price_down=reprice(np.full(6,-.0001)),price_up=reprice(np.full(6,.0001)),units=u),'(Pdown-Pup)/2*units',(reprice(np.full(6,-.0001))-reprice(np.full(6,.0001)))/2*u,1e-6)
for j,(t,c,d) in enumerate(zip(times,par,boot)):
 test('bootstrap',dict(maturity=t,par_coupon=c,prior_discount_factors=boot[:j].tolist()),'(1-c/2*sum(previous))/(1+c/2)',d,1e-10)
 a=0 if j==0 else times[j-1]; da=1 if j==0 else boot[j-1]
 test('forward rate',dict(t1=a,t2=t,D1=da,D2=d),'ln(D1/D2)/(t2-t1)',math.log(da/d)/(t-a),1e-10)
for _,s in summary.iterrows():
 rows=stress[stress.scenario_id==s.scenario_id]
 test('portfolio stress',dict(scenario_id=s.scenario_id,position_pnl=rows.full_repricing_pnl.tolist()),'sum(position pnl)',s.full_repricing_pnl,1e-5)
test('portfolio weight',dict(weights=pf.weight.tolist()),'sum(weights)',1,1e-10)
test('portfolio duration',dict(weights=pf.weight.tolist(),durations=pf.effective_duration.tolist()),'sum(w*duration)',metrics['effective_duration'],1e-8)
test('zero yield',dict(face=100,yield_rate=0,years=5),'face/(1+y)^T',100)
test('negative yield',dict(face=100,yield_rate=-.01,years=5),'face/(1+y)^T',100/.99**5)
test('invalid yield',dict(face=100,yield_rate=-2,frequency=2),'reject 1+y/f<=0',None,0,'INVALID_YIELD_DOMAIN')
test('invalid maturity',dict(years=-1),'reject negative maturity',None,0,'INVALID_MATURITY')
test('invalid price',dict(dirty_price=0),'reject nonpositive target',None,0,'INVALID_PRICE')
test('invalid frequency',dict(frequency=3),'only 1,2,4 supported',None,0,'INVALID_FREQUENCY')
test('invalid discount factor',dict(D1=1,D2=0,t1=0,t2=1),'reject nonpositive DF',None,0,'INVALID_DISCOUNT_FACTOR')
test('invalid forward interval',dict(t1=1,t2=1),'reject t2<=t1',None,0,'INVALID_INTERVAL')
save('validation_cases',tests)
# Reference verification (not application validation).
assert abs(sum(pf.weight)-1)<1e-12
assert np.max(np.abs(boot-D))<1e-12
assert max(abs(x['yield_price_reconciliation']) for x in price)<1e-8
assert max(abs(x['input_z_spread_decimal']-x['recovered_z_spread_decimal']) for x in credit)<1e-10
assert len(set(x['bond_id'] for x in master))==60
assert all(abs(sum(x['principal_cashflow'] for x in cash if x['bond_id']==b)-100)<1e-8 for b in registry)
assert abs(summary.iloc[0].full_repricing_pnl)<1e-8
for name,df in data.items():
 reread=pd.read_csv(P/(name+'.csv'));assert list(reread.columns)==list(df.columns) and len(reread)==len(df)
print('Metrics',metrics); print(summary[['scenario_name','full_repricing_pnl','duration_error','duration_convexity_error']].to_string(index=False));print('tests',len(tests),'cashflows',len(cash),'datasets',len(data))
(P/'metrics.json').write_text(json.dumps(metrics,indent=2,default=float))
