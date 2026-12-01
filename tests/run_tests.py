#!/usr/bin/env python3
"""Bounded loopback-only integration tests; run from project root."""
import subprocess as sp, socket, time, pathlib, contextlib, os, select, sys
E=pathlib.Path('evidence'); E.mkdir(exist_ok=True)
B=pathlib.Path('build'); ext='.exe' if os.name=='nt' else ''
def cmd(n,*a): return [str(B/(n+ext)),*map(str,a)]
def run(n,*a,input=None):
    args=cmd(n,*a); p=sp.run(args,input=input,text=True,capture_output=True,timeout=10); return '$ '+' '.join(args)+'\n'+(input or '')+p.stdout+p.stderr+f'[exit {p.returncode}]\n',p
@contextlib.contextmanager
def server(n,port,*a):
    args=cmd(n,port,*a); f=E/(n+'.server.log'); out=f.open('w'); p=sp.Popen((['stdbuf','-oL','-eL'] if os.name!='nt' else [])+args,stdout=out,stderr=sp.STDOUT,text=True)
    time.sleep(.2)
    if p.poll() is not None: raise RuntimeError(f.read_text())
    try: yield p
    finally:
        p.terminate(); p.wait(timeout=5); out.close()
def log(n,t): (E/(n+'.txt')).write_text(t); print(n,'PASS',flush=True)
def sl(n): return '$ '+str(B/n)+'\n'+(E/(n+'.server.log')).read_text()
def connect(port): return socket.create_connection(('127.0.0.1',port),timeout=3)
def drain(s,delay=.15):
    end=time.monotonic()+delay; result=b''
    while time.monotonic()<end:
        r,_,_=select.select([s],[],[],max(0,end-time.monotonic()))
        if not r: break
        b=s.recv(65536)
        if not b: break
        result+=b
    return result.decode(errors='replace')
def check(condition,msg): assert condition,msg
text,p=run('hello'); check(p.returncode==0,'hello'); log('01_setup',sp.check_output(['g++','--version'],text=True).splitlines()[0]+'\n'+text)
for index,suffix in [(2,''),(3,'2')]:
    sn='daytime_server'+suffix; cn='daytime_client'+suffix
    with server(sn,1313):
        a,p=run(cn,'127.0.0.1',1313); check(p.returncode==0 and len(p.stdout)>15,'daytime')
        b,p=run(cn,'localhost',1313); check(p.returncode==0,'hostname')
        nc=sp.run(['nc','-w','2','127.0.0.1','1313'],capture_output=True,text=True,timeout=4); check(nc.returncode==0 and len(nc.stdout)>15,'nc')
    c,p=run(cn,'127.0.0.1',1313); check(p.returncode!=0,'refused'); log(f'0{index}_daytime'+suffix,sl(sn)+a+b+'$ nc -w 2 127.0.0.1 1313\n'+nc.stdout+c)
with server('echo_server',5000):
    a,p=run('echo_client','127.0.0.1',5000,input='hello\nComputer Networks\n'); check('Echo: hello' in p.stdout and 'Echo: Computer Networks' in p.stdout,'echo')
    nc=sp.run(['nc','-q','1','127.0.0.1','5000'],input='netcat test\n',capture_output=True,text=True,timeout=4); check('netcat test' in nc.stdout,'nc echo')
log('04_echo',sl('echo_server')+a+'$ printf "netcat test\\n" | nc -q 1 127.0.0.1 5000\n'+nc.stdout)
with server('web_server',18080,'www'):
    t=''; tests=[(['-i','http://127.0.0.1:18080/'],'200 OK'),(['-I','http://127.0.0.1:18080/about.html'],'200 OK'),(['-i','http://127.0.0.1:18080/nothing'],'404 Not Found'),(['-i','-X','POST','http://127.0.0.1:18080/'],'405 Method Not Allowed'),(['-i','--path-as-is','http://127.0.0.1:18080/../web_server.cpp'],'400 Bad Request'),(['-i','--path-as-is','http://127.0.0.1:18080/%2e%2e/web_server.cpp'],'400 Bad Request'),(['-i','http://127.0.0.1:18080/style.css'],'200 OK')]
    for a,status in tests:
        p=sp.run(['curl','-sS',*a],text=True,capture_output=True,timeout=10); check(status in p.stdout,status); t+='$ curl -sS '+' '.join(a)+'\n'+p.stdout+'\n'
    raw=connect(18080); raw.sendall(b'GET / HTTP/1.0\r\n\r\n'); r=drain(raw); raw.close(); check('200 OK' in r,'raw http'); t+='Raw TCP GET / HTTP/1.0\n'+r+'\n'
    # Real browser renders the real page served by the C++ application.
    with connect(18080) as idle:
        start=time.monotonic(); p=sp.run(['curl','-sS','-o','/dev/null','-w','%{http_code}','http://127.0.0.1:18080/'],capture_output=True,text=True,timeout=10); elapsed=time.monotonic()-start; check(p.stdout=='200','idle GET'); check('400' in drain(idle),'idle timeout'); t+=f'One idle local connection: GET returned {p.stdout} after {elapsed:.2f}s; idle client received 400.\n'
log('05_web',sl('web_server')+t)
with server('frame_server',5001):
    a,p=run('frame_client','127.0.0.1',5001,'one','two','three'); check(all(x in p.stdout for x in ['ONE','TWO','THREE']),'frame')
log('06_framing',sl('frame_server')+a)
for n,tag in [('thread_server','07_thread'),('select_server','08_select')]:
    with server(n,5000):
        a,b=connect(5000),connect(5000); a.sendall(b'First client\n'); b.sendall(b'Second client\n'); x=drain(a); y=drain(b); check(x=='First client\n' and y=='Second client\n',n); a.close(); b.close(); time.sleep(.1)
    log(tag,sl(n)+'Two clients connected at the same time.\nClient A sent: First client\nClient A received: '+x+'Client B sent: Second client\nClient B received: '+y)
with server('web_server_threaded',18080,'www'):
    with connect(18080) as idle:
        start=time.monotonic(); p=sp.run(['curl','-sS','-o','/dev/null','-w','%{http_code}','http://127.0.0.1:18080/'],capture_output=True,text=True,timeout=8); elapsed=time.monotonic()-start; check(p.stdout=='200' and elapsed<4,'threaded web'); time.sleep(5.1); r=drain(idle); check('400' in r,'timeout')
log('09_threaded_web',sl('web_server_threaded')+f'One idle connection held open.\n$ curl GET /\nHTTP {p.stdout}; elapsed {elapsed:.3f}s\nIdle connection response: '+r.splitlines()[0]+'\n')
with server('chat_server',6000):
    a,b,c=connect(6000),connect(6000),connect(6000); t='';
    def read(label,s):
        global t
        r=drain(s); t+=label+' received:\n'+r; return r
    check('user1' in read('A',a),'default'); check('user2' in read('B',b),'default'); check('user3' in read('C',c),'default')
    def send(label,s,txt):
        global t
        t+=label+' sent: '+repr(txt)+'\n'; s.sendall(txt.encode())
    send('A',a,'/nick Anna\n'); check('is now Anna' in read('B',b),'nick'); read('A',a); read('C',c)
    send('B',b,'/nick Omar\n'); check('is now Omar' in read('A',a),'nick B'); read('B',b); read('C',c)
    send('A',a,'Hello Omar\n'); check('Anna: Hello Omar' in read('B',b),'broadcast'); check('Anna: Hello Omar' in read('C',c),'broadcast 3'); check(not read('A',a),'no echo')
    send('B',b,'/who\n'); check('Users: Anna Omar user3' in read('B',b),'who'); send('B',b,'/nick Anna\n/nick bad-name\n'); r=read('B',b); check('that name is in use' in r and 'invalid name' in r,'validation')
    send('C',c,'Hel'); check(not read('A',a),'partial'); send('C',c,'lo\r\nFirst\nSecond\n'); r=read('A',a); check(all(x in r for x in ['user3: Hello','user3: First','user3: Second']),'framing'); read('B',b)
    send('B',b,'/quit\n'); check('Omar left' in read('A',a),'leave'); read('B',b); b.close(); a.close(); c.close(); time.sleep(.3)
    log('10_chat_protocol',t)
    # Actual compiled clients, both left open while messages arrive.
    pa=sp.Popen(cmd('chat_client','127.0.0.1',6000),stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,text=True); time.sleep(.15)
    pb=sp.Popen(cmd('chat_client','127.0.0.1',6000),stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.STDOUT,text=True); time.sleep(.15)
    def line(p,s): p.stdin.write(s+'\n'); p.stdin.flush(); time.sleep(.15)
    line(pa,'/nick Anna'); line(pb,'/nick Omar'); line(pa,'Hello from the C++ client'); line(pb,'/who'); line(pb,'/quit'); ob=pb.communicate(timeout=5)[0]; line(pa,'/quit'); oa=pa.communicate(timeout=5)[0]; check('Hello from the C++ client' in ob and 'Omar left' in oa and 'Users: Anna Omar' in ob,'C++ chat clients'); log('11_chat_clients','Actual compiled client A (Anna)\n'+oa+'\nActual compiled client B (Omar)\n'+ob)
    # Bounded capacity validation, not a crash attempt.
    peers=[connect(6000) for _ in range(60)]; time.sleep(.3); last=drain(peers[-1]); check('Welcome' in last,'60th connection'); extra=connect(6000); rejected=drain(extra); check('server full' in rejected,'61st rejection'); extra.close(); peers[-1].sendall(b'/who\n'); who=drain(peers[-1]); check(len(who.split('Users: ')[-1].split())==60,'60 names'); log('12_capacity','60 simultaneous local clients connected.\n60th client:\n'+last+'61st client:\n'+rejected+'Names reported by /who: '+str(len(who.split('Users: ')[-1].split()))+'\n'+who)
    for s in peers: s.close()
print('ALL INTEGRATION TESTS PASSED')
