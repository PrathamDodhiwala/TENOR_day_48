from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from functools import lru_cache
import argparse,webbrowser,threading,json
from engine import *
from validate import run
WEB=Path(__file__).parent/'web'
def clean(x):
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
    if isinstance(x,(list,tuple,np.ndarray)):return [clean(v) for v in x]
    if isinstance(x,np.generic):x=x.item()
    if isinstance(x,float) and not math.isfinite(x):return None
    return x
@lru_cache
def initial():
    b=Book();rows,metrics=b.portfolio()
    # Summary fields only; complete security detail is generated on demand.
    summary=[{k:v for k,v in r.items() if k not in ('t','coupon','principal','cashflow','pv','yield_axis','price_axis')} for r in rows]
    return dict(bonds=summary,metrics=metrics,par=b.par,dates=TIMES,spot=-np.log(b.ds)/TIMES,df=b.ds,forward=np.log(np.r_[1,b.ds[:-1]]/b.ds)*2,scenarios=read('interest_rate_scenarios').to_dict('records'),history=read('historical_yield_curves').to_dict('records'),validation=run().to_dict('records'))
def dispatch(op,p):
    b=Book(p.get('par'))
    if op=='bond':return b.detail(p['id'])
    if op=='curve':
        rows,metrics=b.portfolio()
        summaries=[{k:v for k,v in r.items() if k not in ('t','coupon','principal','cashflow','pv','yield_axis','price_axis')} for r in rows]
        return dict(par=b.par,dates=TIMES,spot=-np.log(b.ds)/TIMES,df=b.ds,forward=np.log(np.r_[1,b.ds[:-1]]/b.ds)*2,fit=fit_curves(b.ds),bonds=summaries,metrics=metrics)
    if op=='stress':return b.stress(p['shocks'],p['credit'])
    if op=='strategy':return b.strategies(p['shocks'],float(p['liability']))
    if op=='yield':
        a=b.registry[p['id']];t=a['t'];cf,_=b.cashflows(p['id']);f=a['r']['coupon_frequency'];y=float(p['yield']);return dict(dirty=yield_price(t,cf,f,y),yield_rate=y)
    raise ValueError('UNKNOWN_OPERATION')
class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*a,**kw):super().__init__(*a,directory=str(WEB),**kw)
    def send_json(self,x,status=200):
        data=json.dumps(clean(x),allow_nan=False).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path=='/api/data':
            try:self.send_json(initial())
            except Exception as e:self.send_json({'error':str(e)},500)
        else:super().do_GET()
    def do_POST(self):
        try:
            if not self.path.startswith('/api/'):raise ValueError('UNKNOWN_OPERATION')
            n=int(self.headers.get('Content-Length',0))
            if n>1000000:raise ValueError('REQUEST_TOO_LARGE')
            self.send_json(dispatch(self.path[5:],json.loads(self.rfile.read(n))))
        except Exception as e:self.send_json({'error':str(e)},400)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8050);p.add_argument('--no-browser',action='store_true');a=p.parse_args()
    server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler);url=f'http://127.0.0.1:{a.port}';print('TENOR — '+url,flush=True)
    if not a.no_browser:threading.Timer(.75,lambda:webbrowser.open(url)).start()
    try:server.serve_forever()
    except KeyboardInterrupt:server.server_close()
