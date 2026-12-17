import os, json, time, calendar, urllib.request, urllib.parse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
TOKEN=os.environ.get("MAX_BOT_TOKEN")
if not TOKEN: raise SystemExit("Set MAX_BOT_TOKEN in Railway Variables")
TZ=ZoneInfo(os.getenv("BOT_TIMEZONE","Asia/Novosibirsk"))
BASE="https://platform-api.max.ru"
def api(path,params=None,body=None):
    url=BASE+path+("?" + urllib.parse.urlencode(params) if params else "")
    req=urllib.request.Request(url,data=json.dumps(body).encode() if body is not None else None,headers={"Authorization":TOKEN,"Content-Type":"application/json"})
    with urllib.request.urlopen(req,timeout=45) as r: return json.load(r)
buttons=[["🎂 До дня рождения","🎄 До Нового года"],["☀️ До лета","📅 До любой даты"],["🔄 Обновить","🏠 Главное меню"]]
def send(chat,text,buttons=buttons):
    api("/messages",{"chat_id":chat},{"text":text,"attachments":[{"type":"inline_keyboard","payload":{"buttons":[[{"type":"message","text":b} for b in row] for row in buttons]}}]})
states={}
months=["Январь","Февраль","Март","Апрель","Май","Июнь","Июль","Август","Сентябрь","Октябрь","Ноябрь","Декабрь"]
back=[["🏠 Главное меню"]]
result_buttons=[["🔄 Обновить","🏠 Главное меню"]]
def rows(items,n=3): return [items[i:i+n] for i in range(0,len(items),n)]+back
year_buttons=rows([str(y) for y in range(2000,2021)],4)
month_buttons=rows(months)

targets={}
def annual(now,m,d):
    for y in range(now.year,now.year+9):
        try:
            t=datetime(y,m,d,tzinfo=TZ)
            if t.date()>=now.date(): return t
        except ValueError: pass
    raise ValueError()
def show(chat,target,now):
    if target.date()==now.date(): return send(chat,"🎉 Событие уже сегодня!",result_buttons)
    seconds=max(0,int((target-now).total_seconds()))
    d,r=divmod(seconds,86400); h,r=divmod(r,3600); m,s=divmod(r,60)
    send(chat,f"📅 {target:%d.%m.%Y}\nОсталось: {d} дн. {h} ч. {m} мин. {s} сек.",result_buttons)
def handle(chat,msg):
    now=datetime.now(TZ); msg=msg.strip()
    if msg in ("/start","🏠 Главное меню","Начать"):
        states.pop(chat,None); return send(chat,"👋 Привет! Я «До ДР» — твой персональный бот обратного отсчёта!\n\nХочешь узнать, сколько осталось до любимого праздника или важного события? Я помогу!\n\n🎂 До дня рождения\n🎄 До Нового года\n☀️ До лета\n📅 До любой даты\n\nЯ посчитаю, сколько осталось месяцев, недель, дней, часов, минут и секунд до выбранного события!\n\n👇 Выбирай, до чего будем считать!")
    if msg=="🎂 До дня рождения":
        states[chat]=("year",); return send(chat,"🎂 Выберите год своего рождения.\n\nЕсли вашего года нет среди кнопок, отправьте его сообщением. Например: 2021.",year_buttons)
    if msg=="📅 До любой даты":
        states[chat]="date"; return send(chat,"Введи дату: ДД.ММ.ГГГГ",back)
    if msg=="🔄 Обновить":
        if chat in targets: return show(chat,targets[chat],now)
        return send(chat,"Сначала выбери событие.")
    if msg=="🎄 До Нового года": target=annual(now,1,1)
    elif msg=="☀️ До лета": target=annual(now,6,1)
    else:
        state=states.get(chat)
        if isinstance(state,tuple):
            if state[0]=="year":
                if not msg.isdigit() or not 1900<=int(msg)<=now.year: return send(chat,"Введите корректный год рождения.",year_buttons)
                states[chat]=("month",int(msg))
                return send(chat,"📅 Выберите месяц рождения.",month_buttons)
            if state[0]=="month":
                if msg not in months: return send(chat,"Выберите месяц рождения.",month_buttons)
                month=months.index(msg)+1
                states[chat]=("day",state[1],month)
                return send(chat,"📅 Выберите день рождения.",rows([str(d) for d in range(1,calendar.monthrange(state[1],month)[1]+1)],5))
            if state[0]=="day":
                opts=rows([str(d) for d in range(1,calendar.monthrange(state[1],state[2])[1]+1)],5)
                try:
                    birth=datetime(state[1],state[2],int(msg),tzinfo=TZ)
                    if birth.date()>now.date(): raise ValueError()
                    target=annual(now,birth.month,birth.day)
                except ValueError: return send(chat,"Выберите корректный день рождения.",opts)
                states.pop(chat,None); targets[chat]=target
                return show(chat,target,now)
        try:
            parts=list(map(int,msg.split(".")))
            if len(parts)==2:
                target=annual(now,parts[1],parts[0])
            else: target=datetime(parts[2],parts[1],parts[0],tzinfo=TZ)
            if target.date()<now.date(): return send(chat,"Эта дата уже прошла. Введи будущую дату.",back)
        except (ValueError,IndexError): return send(chat,"Выбери событие или введи корректную дату.")
    states.pop(chat,None); targets[chat]=target; show(chat,target,now)
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from threading import Thread
class MiniAppHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] not in ("/","/index.html"):
            self.send_error(404)
            return
        self.path="/index.html"
        super().do_GET()
Thread(target=ThreadingHTTPServer(("0.0.0.0",int(os.getenv("PORT","8080"))),MiniAppHandler).serve_forever,daemon=True).start()
marker=None
while True:
    try:
        p={"timeout":25,"limit":100}
        if marker is not None: p["marker"]=marker
        result=api("/updates",p)
        marker=result.get("marker",marker)
        for u in result.get("updates",[]):
            try:
                if u.get("update_type")=="bot_started": handle(u["chat_id"],"/start")
                elif u.get("update_type")=="message_created":
                    msg=u["message"]; handle(msg["recipient"]["chat_id"],msg.get("body",{}).get("text") or "")
            except Exception as e: print("Update error:",type(e).__name__,flush=True)
    except Exception as e:
        print("Polling error:",type(e).__name__,flush=True); time.sleep(5)
