"""HTTP test using only standard library plus TENOR dependencies."""
import json,subprocess,sys,time,urllib.request,urllib.error
p=subprocess.Popen([sys.executable,'app.py','--no-browser','--port','8062'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
url='http://127.0.0.1:8062'
try:
    for _ in range(60):
        try:
            with urllib.request.urlopen(url,timeout=.5) as r: assert r.status==200
            break
        except OSError:time.sleep(.25)
    else:raise RuntimeError('Server failed to start')
    def call(k,v):
        req=urllib.request.Request(url+'/api/'+k,data=json.dumps(v).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req) as r:return json.load(r)
    for path in ('/style.css','/app.js','/api/data'):
        with urllib.request.urlopen(url+path) as r:assert r.status==200
    d=call('curve',{});assert len(d['fit'])==2 and len(d['bonds'])==60
    par=[v+.001 for v in d['par']]
    assert call('curve',{'par':par})['metrics']['market_value']<d['metrics']['market_value']
    assert call('bond',{'id':'TN008'})['cashflow']
    assert len(call('stress',{'shocks':[100]*6,'credit':0}))==60
    assert len(call('strategy',{'shocks':[100]*6,'liability':1000000}))==4
    assert call('yield',{'id':'TN001','yield':-.01})['dirty']>100
    try:call('yield',{'id':'TN001','yield':-1})
    except urllib.error.HTTPError as e:assert e.code==400
    else:raise AssertionError('Invalid yield accepted')
    print('HTTP smoke checks passed.')
finally:p.terminate();p.wait()
