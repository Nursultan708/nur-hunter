import html.parser, re, json, time, sqlite3, secrets, threading, os, sys, webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parent
HOME=Path(os.environ.get("HUNTER_HOME",Path.home()/".nurhunter"))
HOME.mkdir(mode=0o700,parents=True,exist_ok=True)
DB=HOME/"orders.db"
RULES={"Сайты":"сайт|лендинг|tilda|wordpress|в[её]рст|web.?design|landing|sayt|frontend|front-end",
"Презентации":"презент|слайд|powerpoint|pptx|taqdimot|slayd|prezent",
"Боты":r"\bбот(?:а|ы|ов|у)?\b|\bbot\b|telegram.?bot|чат.?бот|aiogram",
"Python":"python|пайтон|питон|django|fastapi|парсер",
"Видео":"монтаж|reels|ролик|shorts|montaj|рилс|видео|video",
"Дизайн":"дизайн|баннер|карточк|лого|design|dizayn|figma|инфограф|обложк",
"Приложения":"приложен|android|ios\\b|flutter|ilova|mobile app",
"Excel":"excel|таблиц|sheets|эксел|jадвал|jadval|макрос"}
DEFAULT=dict(channels="vakansi_rus rueventjob zakaz_design zakazi_designers uzdesignfind freelancer_uzbek teamwork_uz Designs_squad webdesign_jobs".lower().split(),categories=list(RULES),interval=120,exclude="",token="",chat="",paused=False)
lock=threading.RLock()
wake=threading.Event()
status={}
key=secrets.token_urlsafe()
demo='--demo' in sys.argv
if demo: DB=HOME/'example.db'
def db():
    c=sqlite3.connect(DB,timeout=15)
    c.row_factory=sqlite3.Row
    return c
def init():
    global cfg
    with db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS prefs (id INTEGER PRIMARY KEY,data TEXT);
        CREATE TABLE IF NOT EXISTS jobs (url TEXT PRIMARY KEY, stamp INTEGER, body TEXT, category TEXT, signature TEXT UNIQUE, star INTEGER DEFAULT 0, sent INTEGER DEFAULT 0);''')
        row=c.execute('select data from prefs').fetchone()
        cfg={**DEFAULT,**(json.loads(row[0]) if row else {})}
class Feed(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.posts=[]
        self.depth=0
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if a.get('data-post'):
            self.posts.append([a['data-post'],'',''])
            self.depth=0
        if not self.posts:return
        if t=='time' and a.get('datetime'):self.posts[-1][1]=a['datetime']
        if t=='div':
            if self.depth:self.depth+=1
            elif 'tgme_widget_message_text' in a.get('class','').split():self.depth=1
        if t=='br':self.handle_data('\n')
    def handle_endtag(self,t):
        if t=='div' and self.depth:self.depth-=1
    def handle_data(self,data):
        if self.depth:self.posts[-1][2]+=data

def classify(body,opt):
    s=body.lower()
    if any(w.strip() in s for w in opt['exclude'].lower().split(',') if w.strip()):return ''
    if re.search('исполнитель найден|закрыт[ао]?\\b|#bajarildi|ищу работу|предлагаю услуги|ищу заказ|#помогу|за доступ|страховой взнос|#rezyume|ish qidir',s):return ''
    if not re.search('ищ[уе]|ищут|нуж|требу|надо|сделать|создать|заказ|разработать|#ищу|ваканси|задач|kerak|buyurtma|izlay|qidir|#aktiv|vakansiya|#фриланс',s):return ''
    return ', '.join(k for k,v in RULES.items() if k in opt['categories'] and re.search(v,s))
def ingest(channel,posts,opt):
    count=0
    with db() as c:
        for path,date,body in posts:
            if not re.fullmatch(re.escape(channel)+r'/\d+',path.lower()):continue
            try:stamp=int(datetime.fromisoformat(date.replace('Z','+00:00')).timestamp())
            except ValueError:continue
            if not -300<=time.time()-stamp<=86400:continue
            url='https://t.me/'+path
            body=body.strip()[:6500]
            if re.search('исполнитель найден|#bajarildi|заказ закрыт',body.lower()):
                c.execute('update jobs set sent=2 where url=?',(url,))
                continue
            category=classify(body,opt)
            if not category:continue
            sig=' '.join(body.lower().split())
            count+=c.execute('insert or ignore into jobs(url,stamp,body,category,signature) values(?,?,?,?,?)',(url,stamp,body,category,sig)).rowcount
    return count
def scan(ch,opt):
    try:
        feed=Feed()
        with urlopen(Request('https://t.me/s/'+ch,headers={'User-Agent':'Mozilla/5.0 NURHunter/1.0'}),timeout=16) as f:
            feed.feed(f.read(4000000).decode('utf8','replace'))
        n=ingest(ch,feed.posts,opt)
        msg=f'Постов {len(feed.posts)} · новых {n}' if any(d and b.strip() for _,d,b in feed.posts) else 'Нет открытых текстов'
    except HTTPError as e:msg='HTTP '+str(e.code)
    except Exception as e:msg='Ошибка '+type(e).__name__
    with lock:status[ch]=time.strftime('%H:%M')+' · '+msg

def bot(token,method,**p):
    data=urlencode(p).encode()
    with urlopen('https://api.telegram.org/bot'+token+'/'+method,data,timeout=12) as f:
        r=json.load(f)
    if not r.get('ok'):raise ValueError('Ошибка Telegram')
    return r['result']
def notify(opt):
    if not opt['chat'] or demo:return
    with db() as c:
        rows=c.execute('select * from jobs where sent=0 and stamp>? order by stamp desc limit 10',(time.time()-86400,)).fetchall()
        for j in rows:
            if cfg!=opt:break
            bot(opt['token'],'sendMessage',chat_id=opt['chat'],text='NUR Hunter • '+j['category']+'\n\n'+j['body'][:1400]+'\n\n'+j['url'],disable_web_page_preview=True,reply_markup=json.dumps({'inline_keyboard':[[{'text':'Открыть пост','url':j['url']}]]}))
            c.execute('update jobs set sent=1 where url=?',(j['url'],))
            c.commit()
            time.sleep(1.2)
def loop():
    while True:
        wake.clear()
        opt=cfg.copy()
        if not opt['paused']:
            try:
                with ThreadPoolExecutor(3) as pool:list(pool.map(lambda x:scan(x,opt),opt['channels']))
                with db() as c:c.execute('delete from jobs where star=0 and stamp<?',(time.time()-2592000,))
                notify(opt)
                status.pop('Система',None)
            except Exception as e:status['Система']='Повтор после ошибки '+type(e).__name__
        wake.wait(opt['interval'])
def update(p):
    global cfg
    opt=cfg.copy()
    if 'channels' in p:
        channels=list(dict.fromkeys(x.lstrip('@').lower() for x in p['channels'].split()))
        cats=[k for k in RULES if k in p['categories']]
        if not cats or not 1<=len(channels)<=50 or not all(re.fullmatch('[a-z0-9_]{4,32}',x) for x in channels):raise ValueError('Укажи 1–50 имён каналов и хотя бы одну категорию')
        opt.update(channels=channels,categories=cats,exclude=p['exclude'][:600],interval=max(60,min(3600,int(p['interval']))))
    if 'pause' in p:opt['paused']=bool(p['pause'])
    if 'disconnect' in p:opt.update(chat='',token='')
    if 'token' in p:
        if demo:raise ValueError('Открой обычный режим')
        token=p['token'].strip()
        if not re.fullmatch(r'\d+:[\w-]{25,}',token):raise ValueError('Проверь токен')
        try:updates=bot(token,'getUpdates',limit=100,timeout=0)
        except Exception:raise ValueError('Нет ответа Telegram. Проверь токен и подключение')
        chats=[u['message']['chat']['id'] for u in updates if u.get('message',{}).get('text')==code and u['message']['chat']['type']=='private' and u['message']['date']>=time.time()-900]
        if not chats:raise ValueError('Пришли код из окна в личку своему боту и повтори')
        bot(token,'sendMessage',chat_id=chats[-1],text='NUR Hunter подключён ✓')
        opt.update(token=token,chat=chats[-1])
    with db() as c:c.execute('replace into prefs values(1,?)',(json.dumps(opt),))
    with lock:
        cfg=opt
        status.clear()
    wake.set()
code='NUR-'+secrets.token_hex(5)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,data,mime='application/json'):
        raw=data if isinstance(data,bytes) else json.dumps(data).encode()
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)
    def valid(self):return self.headers.get('Host') in ('localhost:8765','127.0.0.1:8765')
    def do_GET(self):
        if self.valid() and self.path=='/':self.reply((ROOT/'index.html').read_bytes().replace(b'__KEY__',key.encode()),'text/html')
        else:self.send_error(404)
    def do_POST(self):
        if not self.valid() or self.headers.get('X-Hunter')!=key:return self.send_error(403)
        try:
            p=json.loads(self.rfile.read(max(0,min(12000,int(self.headers['Content-Length'])))))
            with db() as c:
                if 'star' in p:c.execute('update jobs set star=1-star where url=?',(p['star'],))
                elif 'run' in p:wake.set()
                elif p:update(p)
                jobs=[dict(j) for j in c.execute('select url,stamp,body,category,star,sent from jobs order by stamp desc limit 1000')]
            with lock:self.reply(dict(config={k:v for k,v in cfg.items() if k!='token'},jobs=jobs,status=status,code=code,demo=demo,cats=list(RULES)))
        except ValueError as e:self.reply({'error':str(e)[:150]})
        except Exception:self.reply({'error':'Ошибка операции. Проверь подключение и повтори.'})
if __name__=='__main__':
    if os.name=='posix':os.umask(0o077)
    server=ThreadingHTTPServer(('127.0.0.1',8765),Handler)
    init()
    if demo:
        with db() as c:c.execute('delete from jobs')
        ingest('demo',[('demo/'+str(i),datetime.now().isoformat(),b) for i,b in enumerate(['Нужно оформить 12 слайдов PowerPoint для учебного центра. Бюджет 120 000 сум.','Ищем разработчика лендинга для кофейни. Нужны меню и кнопка заказа.','Excel bo‘yicha jadval kerak. Narxi 200 000 so‘m.'])],DEFAULT)
    else:threading.Thread(target=loop,daemon=True).start()
    print('NUR Hunter   http://127.0.0.1:8765   Ctrl+C = stop',flush=True)
    if '--server' not in sys.argv:webbrowser.open('http://127.0.0.1:8765')
    server.serve_forever()
