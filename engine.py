"""TENOR independent bond calculations. Rates decimals, shocks bp at UI, price per INR 100."""
from pathlib import Path
import math,json
import numpy as np
import pandas as pd
from scipy.optimize import brentq,least_squares
from scipy.interpolate import CubicSpline
ROOT=Path(__file__).parent/'finance'
KNOTS=np.array([.5,2,5,10,20,30]); TIMES=np.arange(.5,30.01,.5)
def read(s):return pd.read_csv(ROOT/(s+'.csv'))
def fail(code):raise ValueError(code)
def freq(f):
    if f not in (1,2,4):fail('INVALID_FREQUENCY')
def maturity(t):
    if not np.all(np.isfinite(t)) or np.any(np.asarray(t)<=0):fail('INVALID_MATURITY')
def target(p):
    if not np.isfinite(p) or p<=0:fail('INVALID_PRICE')
def yield_price(t,c,f,y):
    freq(f);t=np.asarray(t,float);c=np.asarray(c,float);maturity(t)
    if not np.isfinite(y) or y<=-f:fail('INVALID_YIELD_DOMAIN')
    if len(t)!=len(c) or np.any(c<0) or not np.all(np.isfinite(c)) or not np.any(c>0):fail('INVALID_CASHFLOW')
    return float(np.dot(c,np.exp(np.clip(-f*t*np.log1p(y/f),-745,700))))
def solve_yield(t,c,f,p):
    target(p);freq(f);fun=lambda y:yield_price(t,c,f,y)-p
    if fun(-f+.0001)*fun(10)>0:fail('NO_BRACKET')
    y=brentq(fun,-f+.0001,10,xtol=1e-13)
    if abs(fun(y))>1e-7:fail('RESIDUAL_TOO_LARGE')
    return y
def y_risk(t,c,f,y):
    p=yield_price(t,c,f,y);t=np.asarray(t);pv=np.asarray(c)*(1+y/f)**(-f*t); mac=float(np.dot(t,pv)/p)
    return mac,mac/(1+y/f),float(np.dot(t*(t+1/f),pv)/p/(1+y/f)**2)
def bootstrap(par):
    par=np.asarray(par,float)
    if len(par)!=60 or not np.all(np.isfinite(par)):fail('INVALID_CURVE_INPUT')
    ds=[]
    for y in par:
        d=(1-y/2*sum(ds))/(1+y/2) if y!=-2 else -1
        if not np.isfinite(d) or d<=0:fail('INVALID_DISCOUNT_FACTOR')
        ds.append(d)
    return np.array(ds)
def df_curve(ds,t,shock=None):
    t=np.asarray(t,float)
    if not np.all(np.isfinite(t)) or np.any(t<0) or np.any(t>30+1e-9):fail('CURVE_EXTRAPOLATION')
    h=0 if shock is None else np.interp(t,KNOTS,shock)
    return np.exp(np.interp(t,np.r_[0,TIMES],np.r_[0,np.log(ds)])-h*t)
def forward(d1,d2,t1,t2):
    if d1<=0 or d2<=0 or not np.isfinite(d1+d2):fail('INVALID_DISCOUNT_FACTOR')
    if t2<=t1:fail('INVALID_INTERVAL')
    return math.log(d1/d2)/(t2-t1)
def solve_z(t,c,ds,p):
    target(p);maturity(t)
    fun=lambda z:float(np.dot(c,ds*np.exp(-z*t)))-p
    if fun(-.5)*fun(.5)>0:fail('NO_BRACKET')
    z=brentq(fun,-.5,.5,xtol=1e-14)
    if abs(fun(z))>1e-8:fail('RESIDUAL_TOO_LARGE')
    return z
def ns(t,b0,b1,b2,tau):
    x=np.maximum(np.asarray(t)/tau,1e-12);a=-np.expm1(-x)/x
    return b0+b1*a+b2*(a-np.exp(-x))
def nss(t,b0,b1,b2,b3,t1,t2):
    x=np.maximum(np.asarray(t)/t2,1e-12);a=-np.expm1(-x)/x
    return ns(t,b0,b1,b2,t1)+b3*(a-np.exp(-x))
def fit_curves(ds):
    spot=-np.log(ds)/TIMES
    def fit(fn,starts,bounds):
        return min((least_squares(lambda p:fn(TIMES,*p)-spot,x,bounds=bounds,max_nfev=1500,xtol=1e-12,ftol=1e-12,gtol=1e-12) for x in starts),key=lambda s:np.sum(s.fun*s.fun))
    out=[]
    for name,fn,starts,bounds in [('NS',ns,[[.07,-.02,.01,t] for t in [1,3,8]],([-.2]*3+[.05],[.3]*3+[50])),('NSS',nss,[[.07,-.02,.01,-.005,a,b] for a,b in [(1,5),(2,8),(4,12)]],([-.2]*4+[.05,.05],[.3]*4+[50,50]))]:
        r=fit(fn,starts,bounds);out.append(dict(name=name,params=r.x.tolist(),rmse_bp=float(np.sqrt(np.mean(r.fun**2))*1e4),success=bool(r.success),values=fn(TIMES,*r.x).tolist()))
    return out
class Book:
    def __init__(self,par=None):
        self.master=read('bond_master');self.quotes=read('bond_market_prices').set_index('bond_id');self.holdings=read('fixed_income_portfolio').set_index('bond_id');self.spreads=read('credit_spreads').set_index('bond_id')
        self.par=np.array(read('yield_curve_inputs').par_yield if par is None else par,float);self.ds=bootstrap(self.par)
        if not self.master.bond_id.is_unique:fail('DUPLICATE_BOND')
        for frame in (self.quotes,self.holdings,self.spreads):
            if not frame.index.is_unique or set(frame.index)!=set(self.master.bond_id):fail('ID_RECONCILIATION')
        self.registry={}
        for r in self.master.to_dict('records'):
            bid=r['bond_id']; f=int(r['coupon_frequency']);freq(f); face=r['face_value'];target(face)
            n=int(round((r['maturity_years']+r['accrued_fraction']/f)*f))
            t=np.arange(1,n+1)/f-r['accrued_fraction']/f;maturity(t)
            principal=np.full(n,face/n) if r['bond_type']=='amortising' else np.r_[np.zeros(n-1),face]
            opening=face-np.r_[0,np.cumsum(principal[:-1])]
            self.registry[bid]=dict(r=r,t=t,principal=principal,opening=opening,units=float(self.holdings.loc[bid,'units']),z=float(self.spreads.loc[bid,'input_z_spread_decimal']))
    def cashflows(self,bid,shock=None):
        a=self.registry[bid];r=a['r'];t=a['t'];f=r['coupon_frequency']
        if r['bond_type']=='floating':
            start=np.r_[0,t[:-1]];rates=(df_curve(self.ds,start,shock)/df_curve(self.ds,t,shock)-1)/(t-start)+r['floating_margin'];rates[0]=r['first_coupon_fixing']
        else:rates=np.full(len(t),r['coupon_rate'])
        coupon=a['opening']*rates/f
        return coupon+a['principal'],coupon
    def price(self,bid,shock=None,spread=0):
        a=self.registry[bid];t=a['t'];cf,_=self.cashflows(bid,shock)
        return float(np.dot(cf,df_curve(self.ds,t,shock)*np.exp(-(a['z']+spread)*t)))
    def detail(self,bid,shock=None):
        a=self.registry[bid];r=a['r'];t=a['t'];f=r['coupon_frequency'];cf,coupon=self.cashflows(bid,shock);dirty=self.price(bid,shock);ai=coupon[0]*r['accrued_fraction'];clean=dirty-ai
        y=solve_yield(t,cf,f,dirty);mac,mod,cx=y_risk(t,cf,f,y)
        bp=.0001;up=self.price(bid,np.full(6,bp));down=self.price(bid,np.full(6,-bp));base=self.price(bid);eff=(down-up)/(2*base*bp);ec=(down+up-2*base)/(base*bp**2)
        kr=[(self.price(bid,-bp*k)-self.price(bid,bp*k))/(2*base*bp) for k in np.eye(6)]
        z=solve_z(t,cf,df_curve(self.ds,t),dirty);gov_y=solve_yield(t,cf,f,float(np.dot(cf,df_curve(self.ds,t))))
        ytc=None
        if pd.notna(r['call_years']):
            i=int(np.argmin(abs(t-r['call_years'])))+1;call=cf[:i].copy();call[-1]+=r['call_price'];ytc=solve_yield(t[:i],call,f,dirty)
        span=np.linspace(max(-f+.01,y-.035),y+.035,81)
        return dict(**r,units=a['units'],dirty=dirty,clean=clean,accrued=ai,ytm=y,current_yield=coupon[0]*f/clean,effective_yield=(1+y/f)**f-1,ytc=ytc,ytw=min(y,ytc) if ytc is not None else y,mac=mac,modified=mod,yield_convexity=cx,duration=eff,convexity=ec,dv01=(down-up)/2,position_dv01=(down-up)/2*a['units'],key_rate=kr,z=z,benchmark_spread=y-gov_y,spread_dv01=(self.price(bid,None,-bp)-self.price(bid,None,bp))/2,market_value=dirty*a['units'],t=t.tolist(),coupon=coupon.tolist(),principal=a['principal'].tolist(),cashflow=cf.tolist(),pv=(cf*df_curve(self.ds,t)*np.exp(-a['z']*t)).tolist(),yield_axis=span.tolist(),price_axis=[yield_price(t,cf,f,v) for v in span],quote_dirty=float(self.quotes.loc[bid,'dirty_price']))
    def portfolio(self):
        rows=[self.detail(b) for b in self.registry];total=sum(r['market_value'] for r in rows)
        for r in rows:r['weight']=r['market_value']/total
        metrics=dict(bond_count=len(rows),market_value=total,ytm=sum(r['weight']*r['ytm'] for r in rows),duration=sum(r['weight']*r['duration'] for r in rows),convexity=sum(r['weight']*r['convexity'] for r in rows),dv01=sum(r['position_dv01'] for r in rows),government_weight=sum(r['weight'] for r in rows if r['issuer_type']=='government'))
        return rows,metrics
    def stress(self,shock,credit):
        h=np.asarray(shock,float)*1e-4;credit=float(credit)*1e-4
        if len(h)!=6 or not np.all(np.isfinite(h)) or not np.isfinite(credit) or max(abs(h))>.2 or abs(credit)>.2:fail('SHOCK_LIMIT_2000_BP')
        rows=[]
        for bid,a in self.registry.items():
            z=credit if a['r']['issuer_type']=='corporate' else 0;f=lambda x:self.price(bid,x*h,x*z);p0=f(0);p1=f(1);e=.001;up=f(e);dn=f(-e);u=a['units'];linear=(up-dn)/(2*e)*u;quad=(up+dn-2*p0)/(2*e*e)*u
            rows.append(dict(bond_id=bid,issuer=a['r']['issuer'],sector=a['r']['sector'],base=p0*u,stressed=p1*u,full=(p1-p0)*u,linear=linear,quadratic=linear+quad))
        return rows
    def strategies(self,shock,liability=1e6):
        target(liability);h=np.asarray(shock)*1e-4
        if len(h)!=6 or not np.all(np.isfinite(h)):fail('INVALID_SHOCK')
        lpv=float(liability*df_curve(self.ds,5));st=float(liability*df_curve(self.ds,5,h))
        sets={'Bullet':[(5,1)],'Barbell':[(2,.625),(10,.375)],'Ladder':[(1,.2),(3,.2),(5,.2),(7,.2),(9,.2)],'Cashflow matched':[(5,1)]}
        return [dict(name=k,legs=v,initial=lpv,asset=float(sum(lpv*w*df_curve(self.ds,t,h)/df_curve(self.ds,t) for t,w in v)),liability=st,duration=sum(t*w for t,w in v),convexity=sum(t*t*w for t,w in v)) for k,v in sets.items()]
