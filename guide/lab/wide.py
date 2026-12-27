"""Generate the wide-variable renewal regression for BLean.
python3 wide.py > good.ndjson
python3 wide.py 2120 --wrong > bad.ndjson
python3 wide.py 1400 > below.ndjson
Expected after the fix: fast pass accepts good and below, both kernels reject bad.
"""
import json,sys
def emit(d):
    print(json.dumps(d, separators=(',',':'),sort_keys=True))
emit({"meta":{"exporter":{"name":"lean4export","version":"3.2.0"},"format":{"version":"3.2.0"},"lean":{"githash":"4b0b4e960f459d46bcc702df65fcda065cba602f","version":"4.38.0-rc1"}}})
names={}
def name(t):
    if t not in names:
        names[t]=len(names)+1
        emit({'in':names[t],'str':{'pre':0,'str':t}})
    return names[t]
rows={}
def node(op,x):
    key=(op,str(x))
    if key not in rows:
        rows[key]=len(rows)
        emit({'ie':rows[key], op:x})
    return rows[key]
prop=node('sort',0)
def app(fn,arg): return node('app',dict(fn=fn,arg=arg))
def var(i): return node('bvar',i)
def bind(body,dom=prop,kind='forallE'):
    return node(kind,dict(name=name('x'),body=body,type=dom,binderInfo='default'))
def many(n,body,kind='forallE'):
    for _ in range(n): body=bind(body,prop,kind)
    return body
def lam(body): return bind(body,prop,'lam')
def ax(text,typ):
    i=name(text)
    emit({'axiom':dict(isUnsafe=False,levelParams=[],name=i,type=typ)})
    return node('const',dict(name=i,us=[]))
def decl(text,typ,value,theorem=False):
    i=name(text)
    bits=dict(all=[i],name=i,levelParams=[],type=typ,value=value)
    if theorem: emit({'thm':bits})
    else: emit({'def':dict(bits,hints={"regular":1},safety="safe")})
    return node('const',dict(name=i,us=[]))
depth=int(sys.argv[1]) if len(sys.argv)>1 else 2120
p=ax('PropA',prop)
q=ax('PropB',prop)
pa=ax('proofA',p)
op=ax('binaryOp',many(2,prop))
consume=ax('consume',bind(prop,bind(prop)))
ax('warmUp',many(30010,prop))
# Applying 64 arguments to a 65-argument projection retains a lambda.
x=many(65,var(64),'lam')
for i in range(64): x=app(x, p if i==0 else q)
choose=decl('chooseA',bind(prop),x)
decl('beforeReset',app(choose,p),pa,True)
# A second large declaration fills the wide-variable lists, then renews.
t=var(1)
for i in range(2,depth+1): t=app(app(op,t),var(i))
ax('growLists',many(30010,app(consume,lam(t))))
proof = ax('proofB',q) if '--wrong' in sys.argv else pa
decl('afterReset',app(choose,q),proof,True)
