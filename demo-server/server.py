#!/usr/bin/env python3
"""LOOPBACK-ONLY Blue Ocean demo REST service.
Not for production: fixed demo credentials, synthetic data, no external payment gateway.
CPython 3.10+, sqlite3, stdlib only. Single-property availability & immutable audit trail.
"""
import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import sys
import threading
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
# v3 provider adapter: server-side, never bundled to static public/ directory.

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'integrations'/'payments'))
from flutterwave_hosted import HostedCheckout, CheckoutOrder, CheckoutError, verify_webhook_hash_v3
from settlement import reconcile_verified, PaymentMismatch
from pricing import migrate as pricing_migrate, price_quote, blocked as pricing_blocked, occupied as pricing_occupied, any_booking_overlap as pricing_any_booking_overlap, available_rooms as pricing_available_rooms, room_count, valid_room, booking_enabled, room_codes, monthly_quote, add_months, MONTHLY_RATE_XAF, PROPERTY_CODES
STATIC = (HERE.parent / 'public') if (HERE.parent / 'public' / 'experience').exists() else (HERE.parent / 'patch' / 'public')
DB_DEFAULT = HERE / 'demo.sqlite3'
DEMO_PASSWORD = os.environ.get('BLUE_OCEAN_DEMO_PASSWORD', 'demo-only-change-me')
ROLES = {
 'reception': ('reception', 'MIAGUE'), 'manager': ('manager', 'MIAGUE'),
 'housekeeping': ('housekeeping','MIAGUE'), 'finance': ('finance','MIAGUE'),
 'maintenance': ('maintenance','MIAGUE'), 'owner': ('owner','ALL')
}
VIEWS = {
 'reception': {'dashboard','bookings','calendar','arrivals','guests','housekeeping','maintenance'},
 'manager': {'dashboard','bookings','calendar','arrivals','guests','housekeeping','folios','payments','maintenance','reports','portfolio','people','settings'},
 'housekeeping': {'dashboard','housekeeping'},
 'finance': {'dashboard','folios','payments','reports','bookings'},
 'maintenance': {'dashboard','maintenance'},
 'owner': {'dashboard','bookings','calendar','arrivals','guests','housekeeping','folios','payments','maintenance','reports','portfolio','people','settings'}
}
ACTION_ROLES = {
 'booking:create': {'reception','manager'},
 'booking:confirm': {'reception','manager'}, 'booking:cancel': {'reception','manager'},
 'booking:checkin': {'reception','manager'}, 'booking:checkout': {'reception','manager'},
 'task:create': {'housekeeping','manager'}, 'task:update': {'housekeeping','manager'},
 'maintenance:create': {'maintenance','manager','reception'}, 'maintenance:update': {'maintenance','manager'},
 'folio:charge': {'finance','manager'},
 'payment:test-settle': {'finance','manager'},
 'pricing:write': {'manager'}, 'inventory:block': {'manager'}
}
SESSIONS = {} # memory-only, expiry on each read; invalidated on restart
SESS_LOCK = threading.RLock()


try:
 DOUALA_TZ=ZoneInfo('Africa/Douala')
except ZoneInfoNotFoundError:
 # Windows may not include IANA tzdata; Cameroon observes UTC+01:00.
 DOUALA_TZ=timezone(timedelta(hours=1))

def iso_today(): return datetime.now(DOUALA_TZ).date().isoformat()
def utcnow(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def json_body(handler):
 length = int(handler.headers.get('content-length', '0'))
 if length > 12000: raise ValueError('Payload too large')
 return json.loads(handler.rfile.read(length) or b'{}')
def clean(value, maxlen=120): return str(value or '').strip()[:maxlen]
def nights(a,b):
 try: aa=date.fromisoformat(a);bb=date.fromisoformat(b)
 except (ValueError,TypeError): raise ValueError('Dates must be YYYY-MM-DD')
 if aa < date.fromisoformat(iso_today()): raise ValueError('Arrival date must be today or later')
 n=(bb-aa).days
 if not 1<=n<=180: raise ValueError('Length of stay must be 1–180 nights')
 return n

class ClosingConnection(sqlite3.Connection):
 def __exit__(self,*args):
  try: return super().__exit__(*args)
  finally: self.close()

def init_db(path):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
 with sqlite3.connect(path, factory=ClosingConnection) as cx:
  cx.execute('PRAGMA journal_mode=WAL')
  cx.executescript('''
   CREATE TABLE IF NOT EXISTS bookings (
     id INTEGER PRIMARY KEY AUTOINCREMENT, reference TEXT UNIQUE NOT NULL,
     property TEXT NOT NULL DEFAULT 'MIAGUE', guest TEXT NOT NULL,
     email TEXT NOT NULL, phone TEXT DEFAULT '', checkin TEXT NOT NULL,
     checkout TEXT NOT NULL, guests INTEGER NOT NULL, nights INTEGER NOT NULL,
     estimate_xaf INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'pending', room_number TEXT NOT NULL DEFAULT '',
     created_at TEXT NOT NULL, updated_at TEXT NOT NULL
   );
   CREATE TABLE IF NOT EXISTS tasks (id INTEGER PRIMARY KEY AUTOINCREMENT,
     property TEXT NOT NULL DEFAULT 'MIAGUE', room TEXT NOT NULL, title TEXT NOT NULL,
     status TEXT NOT NULL DEFAULT 'open', assignee TEXT DEFAULT '',created_at TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS maintenance (id INTEGER PRIMARY KEY AUTOINCREMENT,
     property TEXT NOT NULL DEFAULT 'MIAGUE', room TEXT NOT NULL, title TEXT NOT NULL,
     priority TEXT NOT NULL DEFAULT 'normal', status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS charges (id INTEGER PRIMARY KEY AUTOINCREMENT,
     booking_id INTEGER NOT NULL REFERENCES bookings(id), label TEXT NOT NULL,
     amount_xaf INTEGER NOT NULL CHECK(amount_xaf>0), created_at TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS payment_intents (id INTEGER PRIMARY KEY AUTOINCREMENT,
     booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id),
     provider TEXT NOT NULL DEFAULT 'DEMO_ONLY', external_reference TEXT NOT NULL UNIQUE,
     amount_xaf INTEGER NOT NULL CHECK(amount_xaf>0), currency TEXT NOT NULL DEFAULT 'XAF',
     state TEXT NOT NULL DEFAULT 'awaiting_payment',
     provider_transaction_id TEXT DEFAULT '', updated_at TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS interests (id INTEGER PRIMARY KEY AUTOINCREMENT,
     reference TEXT UNIQUE NOT NULL, property TEXT NOT NULL, guest TEXT NOT NULL,
     email TEXT NOT NULL, movein TEXT, message TEXT NOT NULL, created_at TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS enquiries (id INTEGER PRIMARY KEY AUTOINCREMENT,
     reference TEXT UNIQUE NOT NULL, guest TEXT NOT NULL, email TEXT NOT NULL,
     reason TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS audit (id INTEGER PRIMARY KEY AUTOINCREMENT,
     actor TEXT NOT NULL, action TEXT NOT NULL, entity TEXT NOT NULL,
     reference TEXT NOT NULL, created_at TEXT NOT NULL);
  ''')
  if 'room_number' not in [row[1] for row in cx.execute('PRAGMA table_info(bookings)')]:
   cx.execute("ALTER TABLE bookings ADD COLUMN room_number TEXT NOT NULL DEFAULT ''")
  booking_columns = {row[1] for row in cx.execute('PRAGMA table_info(bookings)')}
  if 'identity_type' not in booking_columns:
   cx.execute("ALTER TABLE bookings ADD COLUMN identity_type TEXT NOT NULL DEFAULT ''")
  if 'identity_number' not in booking_columns:
   cx.execute("ALTER TABLE bookings ADD COLUMN identity_number TEXT NOT NULL DEFAULT ''")
  if 'subtotal_xaf' not in booking_columns:
   cx.execute("ALTER TABLE bookings ADD COLUMN subtotal_xaf INTEGER")
  if 'discount_percent' not in booking_columns:
   cx.execute("ALTER TABLE bookings ADD COLUMN discount_percent INTEGER NOT NULL DEFAULT 0")
  if 'discount_xaf' not in booking_columns:
   cx.execute("ALTER TABLE bookings ADD COLUMN discount_xaf INTEGER NOT NULL DEFAULT 0")
  if 'original_estimate_xaf' not in booking_columns:
   cx.execute("ALTER TABLE bookings ADD COLUMN original_estimate_xaf INTEGER")
  pricing_migrate(cx)
  if 'checkout_url' not in [row[1] for row in cx.execute('PRAGMA table_info(payment_intents)')]:
   cx.execute("ALTER TABLE payment_intents ADD COLUMN checkout_url TEXT DEFAULT ''")
  cx.execute("INSERT OR IGNORE INTO tasks(id,property,room,title,status,assignee,created_at) VALUES (1,'MIAGUE','Studio 01','Contrôle avant arrivée','open','',?)",(utcnow(),))
 return path

def connection(path):
 cx=sqlite3.connect(path, timeout=6, factory=ClosingConnection)
 cx.row_factory=sqlite3.Row
 cx.execute('PRAGMA foreign_keys=ON')
 return cx

def rows(cx,q,p=()):return [dict(r) for r in cx.execute(q,p).fetchall()]
def one(cx,q,p=()):
 r=cx.execute(q,p).fetchone();return dict(r) if r else None

def conflict(cx,checkin,checkout,exclude=None,code='MIAGUE'):
 return pricing_blocked(cx,checkin,checkout,code) or pricing_occupied(cx,checkin,checkout,exclude,code)

def room_conflict(cx,room_number,checkin,checkout,exclude=None):
 # Room codes carry the property prefix, so the code alone identifies the room.
 q="SELECT 1 FROM bookings WHERE room_number=? AND status IN ('confirmed','checked_in') AND checkin<? AND checkout>? AND (? IS NULL OR id<>?) LIMIT 1"
 return bool(cx.execute(q,(room_number,checkout,checkin,exclude,exclude)).fetchone())

def create_booking(cx, payload, actor='guest'):
 requested=str(payload.get('property') or 'miague').lower()
 if requested.upper() in MONTHLY_RATE_XAF:return create_monthly_booking(cx,payload,actor,requested.upper())
 if requested not in ('miague','miague-studio'):
  raise ValueError('Unknown residence')
 a=clean(payload.get('checkin'),10);b=clean(payload.get('checkout'),10);n=nights(a,b)
 guest=clean(payload.get('guest'),100);email=clean(payload.get('email'),160).lower()
 if not 2<=len(guest)<=100 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise ValueError('Valid guest name and email are required')
 guests=int(payload.get('guests',1))
 if not 1<=guests<=2:raise ValueError('Miague studios accommodate 1 or 2 guests')
 if actor=='guest' and not booking_enabled(cx):raise ValueError('Booking is currently closed for this residence')
 quote=price_quote(cx,a,b,guests)
 if not quote['available']:raise ValueError('Dates unavailable in demo inventory')
 phone=clean(payload.get('phone'),32)
 identity_type=clean(payload.get('identity_type'),16) if actor != 'guest' else ''
 identity_number=clean(payload.get('identity_number'),100) if actor != 'guest' else ''
 if (identity_type or identity_number) and (identity_type not in ('CNI','PASSPORT') or not identity_number):raise ValueError('Valid identity document type and number are required')
 ref='BO-'+secrets.token_hex(4).upper();now=utcnow()
 cx.execute('''INSERT INTO bookings(reference,guest,email,phone,checkin,checkout,guests,nights,estimate_xaf,created_at,updated_at,identity_type,identity_number,subtotal_xaf)
 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(ref,guest,email,phone,a,b,guests,n,quote['total_estimate_xaf'],now,now,identity_type,identity_number,quote['subtotal_xaf']))
 cx.execute('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES (?,?,?,?,?)',(actor,'booking:create','booking',ref,now))
 return one(cx,'SELECT * FROM bookings WHERE reference=?',(ref,))

def create_monthly_booking(cx,payload,actor,code):
 guest=clean(payload.get('guest'),100);email=clean(payload.get('email'),160).lower()
 if not 2<=len(guest)<=100 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise ValueError('Valid guest name and email are required')
 if actor=='guest' and not booking_enabled(cx,code):raise ValueError('Booking is currently closed for this residence')
 quote=monthly_quote(cx,code,clean(payload.get('checkin'),10),payload.get('months'),payload.get('guests',1))
 if not quote['available']:raise ValueError('No room is available for these months')
 identity_type=clean(payload.get('identity_type'),16) if actor != 'guest' else ''
 identity_number=clean(payload.get('identity_number'),100) if actor != 'guest' else ''
 if (identity_type or identity_number) and (identity_type not in ('CNI','PASSPORT') or not identity_number):raise ValueError('Valid identity document type and number are required')
 ref='BO-'+secrets.token_hex(4).upper();now=utcnow()
 cx.execute('''INSERT INTO bookings(reference,property,guest,email,phone,checkin,checkout,guests,nights,estimate_xaf,created_at,updated_at,subtotal_xaf,identity_type,identity_number)
 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)''',(ref,code,guest,email,clean(payload.get('phone'),32),quote['checkin'],quote['checkout'],quote['guests'],quote['nights'],quote['total_estimate_xaf'],now,now,quote['subtotal_xaf'],identity_type,identity_number))
 cx.execute('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES (?,?,?,?,?)',(actor,'booking:create','booking',ref,now))
 return one(cx,'SELECT * FROM bookings WHERE reference=?',(ref,))

def transition(cx,id,action,actor,early_checkin_confirmed=False):
 item=one(cx,'SELECT * FROM bookings WHERE id=?',(id,))
 if not item:raise LookupError('Reservation not found')
 table={'confirm':('pending','confirmed'),'cancel':('pending','cancelled'),'checkin':('confirmed','checked_in'),'checkout':('checked_in','checked_out')}
 if action not in table:raise ValueError('Unknown transition')
 before,after=table[action]
 if item['status']!=before:raise ValueError(f'Cannot {action} from {item["status"]}')
 early=action=='checkin' and item['checkin']>iso_today()
 if early and early_checkin_confirmed is not True:raise ValueError('Early check-in requires explicit confirmation')
 if early and item.get('room_number') and room_conflict(cx,item['room_number'],iso_today(),item['checkout'],id):
  raise ValueError('Assigned room is already occupied for early check-in dates')
 if action=='confirm' and conflict(cx,item['checkin'],item['checkout'],id,item['property']):raise ValueError('Confirmed stay overlaps an existing booking')
 today_str=iso_today()
 new_checkin=today_str if early else item['checkin']
 new_nights=max(1,(date.fromisoformat(item['checkout'])-date.fromisoformat(new_checkin)).days) if early else item['nights']
 cx.execute('UPDATE bookings SET status=?,checkin=?,nights=?,updated_at=? WHERE id=?',(after,new_checkin,new_nights,utcnow(),id))
 cx.execute('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES (?,?,?,?,?)',(actor,'booking:'+action,'booking',item['reference'],utcnow()))
 if early:cx.execute('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES (?,?,?,?,?)',(actor,'booking:early_checkin_confirmed','booking',item['reference'],utcnow()))
 return one(cx,'SELECT * FROM bookings WHERE id=?',(id,))

def snapshot(cx,role):
 bookings=rows(cx,"SELECT id,reference,property,guest,email,phone,checkin,checkout,guests,nights,estimate_xaf,discount_percent,discount_xaf,status,room_number,created_at FROM bookings ORDER BY id DESC")
 if role in ('reception','manager'):
  identities={row['id']: row for row in rows(cx, "SELECT id,identity_type,identity_number FROM bookings")}
  for booking in bookings:
   booking.update(identities.get(booking['id'], {}))
 for booking in bookings:
  if booking['status']=='pending':
   occupied= {r[0] for r in cx.execute("SELECT room_number FROM bookings WHERE status IN ('confirmed','checked_in') AND checkin<? AND checkout>? AND room_number<>''",(booking['checkout'],booking['checkin']))}
   blocked=pricing_blocked(cx,booking['checkin'],booking['checkout'],booking['property'])
   booking['available_room_numbers']=[] if blocked else [room for room in room_codes(cx,booking['property']) if room not in occupied]
  else: booking['available_room_numbers']=[]
 tasks=rows(cx,"SELECT * FROM tasks ORDER BY id DESC")
 m=rows(cx,"SELECT * FROM maintenance ORDER BY id DESC")
 charges=rows(cx,"SELECT c.*,b.reference,b.status booking_status FROM charges c JOIN bookings b ON b.id=c.booking_id ORDER BY c.id DESC")
 payments=rows(cx,"SELECT p.external_reference,p.amount_xaf,p.currency,p.state,p.provider_transaction_id,b.reference booking_reference FROM payment_intents p JOIN bookings b ON b.id=p.booking_id ORDER BY p.id DESC") if role in ('manager','finance') else []
 today=iso_today()
 metrics={
 'arrivals':sum(x['status']=='confirmed' and x['checkin']==today for x in bookings),
 'departures':sum(x['status']=='checked_in' and x['checkout']==today for x in bookings),
 'pending':sum(x['status']=='pending' for x in bookings),
 'units':sum(room_count(cx,c) for c in PROPERTY_CODES),'units_available':sum(pricing_available_rooms(cx,today,(date.fromisoformat(today)+timedelta(days=1)).isoformat(),code=c) for c in PROPERTY_CODES),'tasks_open':sum(x['status']=='open' for x in tasks),
 'tasks_progress':sum(x['status']=='in_progress' for x in tasks),
 'tasks_done':sum(x['status']=='done' for x in tasks),
 'folios_open':sum(x['status'] in ('checked_in','confirmed') for x in bookings),
 'billed':sum(x['amount_xaf'] for x in charges),
 'settled':sum(x['amount_xaf'] for x in rows(cx, "SELECT amount_xaf FROM payment_intents WHERE state='paid'")),
 'revenue':0,
 'total_requests':len(bookings),'confirmed':sum(x['status'] in ('confirmed','checked_in','checked_out') for x in bookings),
 'cancelled':sum(x['status']=='cancelled' for x in bookings)
 }
 # Data-minimization for roles without finance and guest details.
 if role=='housekeeping':bookings=[];charges=[];m=[]
 if role=='maintenance':bookings=[];charges=[];tasks=[]
 if role=='owner':tasks=[];m=[]
 if role=='finance':
  tasks=[];m=[]
  bookings=[{k:v for k,v in b.items() if k!='phone'} for b in bookings]
 if role=='reception':charges=[]
 calendar_bookings=rows(cx, "SELECT checkin,checkout,status,room_number,property FROM bookings WHERE status IN ('pending','confirmed','checked_in','checked_out')") if role in ('reception','manager','owner') else []
 calendar_blocks=rows(cx, "SELECT from_date,to_date,property FROM inventory_blocks") if role in ('reception','manager','owner') else []
 report_daily=rows(cx, "SELECT substr(created_at,1,10) AS day,COUNT(*) AS count FROM bookings GROUP BY substr(created_at,1,10) ORDER BY day DESC LIMIT 12") if role in ('owner','manager','finance') else []
 report_daily.reverse()
 residences=rows(cx,'SELECT code,enabled,units FROM properties ORDER BY CASE code WHEN \'MIAGUE\' THEN 0 WHEN \'EBENE\' THEN 1 ELSE 2 END')
 return dict(residences=residences,bookings=bookings,calendar_bookings=calendar_bookings,calendar_blocks=calendar_blocks,report_daily=report_daily,today=today,tasks=tasks,maintenance=m,charges=charges,payments=payments,metrics=metrics,
  simulated_settlement_enabled=os.environ.get('BLUE_OCEAN_ENABLE_SIMULATED_SETTLEMENT')=='YES',
  demo=True,payment='DISABLED',upstream_pms='NOT_CONNECTED',currency='XAF')

class Handler(SimpleHTTPRequestHandler):
 server_version='BlueOceanDemo/0.3'
 def __init__(self,*a,**kw):super().__init__(*a,directory=str(STATIC),**kw)
 def log_message(self,fmt,*args):
  if os.environ.get('BLUE_OCEAN_HTTP_LOG')=='1':super().log_message(fmt,*args)
 def end_headers(self):
  self.send_header('X-Content-Type-Options','nosniff')
  self.send_header('Referrer-Policy','strict-origin-when-cross-origin')
  self.send_header('X-Frame-Options','DENY')
  self.send_header('Content-Security-Policy',"default-src 'self' https://sciblueocean.com; img-src 'self' https://sciblueocean.com data:; style-src 'self' https://fonts.googleapis.com 'unsafe-inline'; font-src 'self' https://fonts.gstatic.com; connect-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'")
  super().end_headers()
 def send_json(self,status,data,headers=None):
  body=json.dumps(data,ensure_ascii=False,default=str).encode()
  self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)))
  for k,v in (headers or {}).items():self.send_header(k,v)
  self.end_headers();self.wfile.write(body)
 def user(self):
  cookie=self.headers.get('Cookie','')
  match=re.search(r'(?:^|;\s*)bo_demo_session=([a-f0-9]{64})(?:;|$)',cookie)
  if not match:return None
  token=match.group(1)
  with SESS_LOCK:
   session=SESSIONS.get(token)
   if not session:return None
   if session['expires']<datetime.now(timezone.utc):
    SESSIONS.pop(token,None);return None
   return dict(session)
 def guard(self,action=None):
  s=self.user()
  if not s:self.send_json(401,{'error':'Demo session expired or missing'});return None
  if action and s['role'] not in ACTION_ROLES.get(action,set()):
   self.send_json(403,{'error':'Forbidden for this role'});return None
  if self.command=='POST' and self.headers.get('X-Demo-CSRF','')!=s['csrf']:
   self.send_json(403,{'error':'CSRF token required'});return None
  return s
 def route(self):return urlsplit(self.path).path
 def do_GET(self):
  p=self.route()
  if p=='/':self.send_response(302);self.send_header('Location','/experience/');self.end_headers();return
  if p=='/api/demo/health':return self.send_json(200,{'ok':True,'mode':'DEMO_LOCAL_ONLY','payment':'DISABLED'})
  if p=='/api/demo/flutterwave/callback':
   # This is a loopback-only integration harness. For real external callbacks,
   # deploy a secure HTTPS integration service, not this demo server.
   params=parse_qs(urlsplit(self.path).query)
   txid=params.get('transaction_id',[''])[0]
   key=os.getenv('FLW_SECRET_KEY','')
   callback=os.getenv('FLW_CALLBACK_URL','')
   if os.getenv('BLUE_OCEAN_ENABLE_FLW_TEST_CHECKOUT')!='YES' or not key.startswith('FLWSECK_TEST'):
    return self.send_json(503,{'error':'Payment provider not enabled in test mode'})
   try:
    with connection(self.server.db_path) as cx:
     cx.execute('BEGIN IMMEDIATE')
     result=reconcile_verified(cx,txid,key,callback)
    return self.send_json(200,{'verified':True,'payment':result,'mode':'TEST_ONLY'})
   except (ValueError,CheckoutError,PaymentMismatch) as e:return self.send_json(409,{'error':str(e)})

  if p in ('/api/demo/public/quote','/api/demo/public/availability'):
   q=parse_qs(urlsplit(self.path).query)
   a=q.get('checkin',[''])[0];b=q.get('checkout',[''])[0]
   try:
    with connection(self.server.db_path) as cx:
     quote=price_quote(cx,a,b,q.get('guests',['1'])[0],q.get('property',['miague'])[0])
   except (ValueError,TypeError) as e:return self.send_json(400,{'error':str(e)})
   if p.endswith('/availability'):
    return self.send_json(200, {'property':'miague','available':quote['available'],
      'nights':quote['nights'],'total_indicative_xaf':quote['total_estimate_xaf'],
      'currency':'XAF','not_a_guaranteed_booking':True,'breakdown':quote})
   return self.send_json(200, quote)
  if p=='/api/demo/public/lookup':
   q=parse_qs(urlsplit(self.path).query);ref=clean(q.get('reference',[''])[0],24);email=clean(q.get('email',[''])[0],160).lower()
   with connection(self.server.db_path) as cx:
    item=one(cx,'SELECT id,reference,checkin,checkout,guests,estimate_xaf,status FROM bookings WHERE reference=? AND email=?',(ref,email))
    if item:
     intent=one(cx, 'SELECT state,amount_xaf,currency,external_reference FROM payment_intents WHERE booking_id=?',(item['id'],))
     del item['id'];item['payment']=intent or {'state':'not_initiated'}
   return self.send_json(200,{'booking':item}) if item else self.send_json(404,{'error':'No matching demo request'})
  if p=='/api/demo/analytics/summary':
   s=self.guard()
   if not s:return
   if s['role'] not in ('manager','owner'):
    return self.send_json(403,{'error':'Analytics limited to authorized management roles'})
   with connection(self.server.db_path) as cx:
    events=rows(cx,'SELECT event,COUNT(*) count FROM conversion_events GROUP BY event ORDER BY event')
    daily=rows(cx,'SELECT substr(created_at,1,10) day,event,COUNT(*) count FROM conversion_events GROUP BY substr(created_at,1,10),event ORDER BY day DESC LIMIT 120')
   return self.send_json(200,{'mode':'DEMO_LOCAL_ONLY','counts':events,'daily':daily,'identity_tracking':False})
  if p=='/api/demo/me':
   s=self.guard()
   if s:return self.send_json(200,{'role':s['role'],'property':s['property'],'views':sorted(VIEWS[s['role']]),'csrf':s['csrf'],'demo':True})
   return
  if p=='/api/demo/snapshot':
   s=self.guard()
   if not s:return
   with connection(self.server.db_path) as cx:out=snapshot(cx,s['role'])
   return self.send_json(200,out)
  if p.startswith('/api/'):return self.send_json(404,{'error':'Unknown API endpoint'})
  return super().do_GET()
 def do_POST(self):
  p=self.route()
  if not p.startswith('/api/demo/'):return self.send_json(404,{'error':'Unknown API endpoint'})
  if p=='/api/demo/flutterwave/webhook':
   key=os.getenv('FLW_SECRET_KEY','');secret=os.getenv('FLW_SECRET_HASH','')
   if os.getenv('BLUE_OCEAN_ENABLE_FLW_TEST_CHECKOUT')!='YES' or not key.startswith('FLWSECK_TEST'):
    return self.send_json(503,{'error':'Payment provider not enabled in test mode'})
   if not verify_webhook_hash_v3(self.headers.get('verif-hash',''),secret):
    return self.send_json(401,{'error':'Invalid webhook signature'})
   try:body=json_body(self)
   except (ValueError,json.JSONDecodeError) as e:return self.send_json(400,{'error':str(e)})
   data=body.get('data') if isinstance(body,dict) else None
   transaction_id=data.get('id') if isinstance(data,dict) else None
   if transaction_id is None:return self.send_json(400,{'error':'Missing transaction'})
   try:
    with connection(self.server.db_path) as cx:
     cx.execute('BEGIN IMMEDIATE')
     result=reconcile_verified(cx,str(transaction_id),key,os.getenv('FLW_CALLBACK_URL',''))
    return self.send_json(200,{'received':True,'verified':True,'state':result['state']})
   except (ValueError,CheckoutError,PaymentMismatch) as e:return self.send_json(409,{'error':str(e)})
  try:body=json_body(self)
  except (ValueError,json.JSONDecodeError) as e:return self.send_json(400,{'error':str(e)})
  if p=='/api/demo/logout':
   s=self.user();cookie=self.headers.get('Cookie','');m=re.search(r'bo_demo_session=([a-f0-9]{64})',cookie)
   if m:
    with SESS_LOCK:SESSIONS.pop(m.group(1),None)
   return self.send_json(200,{'ok':True},{'Set-Cookie':'bo_demo_session=; Max-Age=0; HttpOnly; SameSite=Strict; Path=/'})
  if p=='/api/demo/login':
   name=clean(body.get('user'),30)
   if name not in ROLES or not hmac.compare_digest(str(body.get('password','')),DEMO_PASSWORD):return self.send_json(401,{'error':'Invalid demo credentials'})
   token=secrets.token_hex(32);csrf=secrets.token_hex(16)
   with SESS_LOCK:SESSIONS[token]={'role':ROLES[name][0],'property':ROLES[name][1],'csrf':csrf,'expires':datetime.now(timezone.utc)+timedelta(hours=2)}
   return self.send_json(200,{'ok':True,'role':name,'csrf':csrf}, {'Set-Cookie':f'bo_demo_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=7200'})
  if p=='/api/demo/public/event':
   event=clean(body.get('event'),40)
   if event not in {'property_viewed','dates_selected','quote_shown','booking_started','booking_submitted','payment_verified'}:
    return self.send_json(400,{'error':'Unrecognized event'})
   locale=clean(body.get('locale'),2)
   if locale not in ('fr','en'):return self.send_json(400,{'error':'Invalid locale'})
   path=clean(body.get('path'),120).split('?')[0]
   if not path.startswith('/experience/'):return self.send_json(400,{'error':'Invalid page path'})
   with connection(self.server.db_path) as cx:
    cx.execute('INSERT INTO conversion_events(event,property,locale,path,created_at) VALUES (?,?,?,?,?)',
      (event,'MIAGUE',locale,path,utcnow()))
   return self.send_json(202,{'accepted':True,'demo':True})
  if p=='/api/demo/public/payment-intent':
   # Reference + email act as a demo lookup capability; HTTPS authenticated guest required in production.
   ref=clean(body.get('reference'),24);email=clean(body.get('email'),160).lower()
   if not ref or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):return self.send_json(400,{'error':'Reference and email required'})
   with connection(self.server.db_path) as cx:
    cx.execute('BEGIN IMMEDIATE')
    booking=one(cx,"SELECT * FROM bookings WHERE reference=? AND email=? AND property='MIAGUE'",(ref,email))
    if not booking:return self.send_json(404,{'error':'Booking not found'})
    if booking['status'] not in ('confirmed','checked_in'):
     return self.send_json(409,{'error':'Staff must confirm booking before payment'})
    intent=one(cx,'SELECT * FROM payment_intents WHERE booking_id=?',(booking['id'],))
    if not intent:
     pid='BO-PAY-'+secrets.token_hex(6).upper()
     cx.execute('INSERT INTO payment_intents(booking_id,external_reference,amount_xaf,updated_at) VALUES (?,?,?,?)',(booking['id'],pid,booking['estimate_xaf'],utcnow()))
     cx.execute('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES (?,?,?,?,?)',('guest','payment:intent','booking',ref,utcnow()))
     intent=one(cx,'SELECT * FROM payment_intents WHERE booking_id=?',(booking['id'],))
   checkout_url=None
   # ACTUAL provider API call available ONLY with explicit TEST key and sandbox opt-in.
   # This reference service always binds to 127.0.0.1. Production must implement
   # authenticated guest sessions, rate limits, queue/webhooks, and deployment separately.
   key=os.getenv('FLW_SECRET_KEY','')
   callback=os.getenv('FLW_CALLBACK_URL','')
   enabled=(os.getenv('BLUE_OCEAN_ENABLE_FLW_TEST_CHECKOUT')=='YES' and key.startswith('FLWSECK_TEST'))
   if enabled and intent['state'] not in ('paid','failed'):
    if intent.get('checkout_url'):
     checkout_url=intent['checkout_url']
    else:
     try:
      order=CheckoutOrder(intent['external_reference'],intent['amount_xaf'],booking['email'],booking['guest'],callback)
      checkout_url=HostedCheckout(key).create(order)
     except CheckoutError as e:
      return self.send_json(502,{'error':'Flutterwave test checkout unavailable: '+str(e)})
     with connection(self.server.db_path) as cx:
      cx.execute('BEGIN IMMEDIATE')
      cx.execute("UPDATE payment_intents SET provider='FLUTTERWAVE_TEST',checkout_url=?,updated_at=? WHERE id=? AND state='awaiting_payment'",(checkout_url,utcnow(),intent['id']))
   return self.send_json(200,{'mode':'DEMO_TEST_ONLY','intent':{'reference':intent['external_reference'],'state':intent['state'],'currency':'XAF','amount_xaf':intent['amount_xaf']},'checkout_url':checkout_url,'message':'TEST checkout' if checkout_url else 'Provider credentials not connected; no payment is collected.'})
  if p in ('/api/demo/public/interest','/api/demo/public/contact'):
   # Loopback demo database only. No outbound email and never a production guest identity.
   if clean(body.get('website')):return self.send_json(200,{'reference':'DISCARDED','mode':'DEMO_ONLY'})
   guest=clean(body.get('guest'),100);email=clean(body.get('email'),160).lower()
   if len(guest)<2 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):
    return self.send_json(400,{'error':'Valid name and email required'})
   reference=('INT-' if p.endswith('interest') else 'MSG-')+secrets.token_hex(5).upper()
   with connection(self.server.db_path) as cx:
    cx.execute('BEGIN IMMEDIATE')
    if p.endswith('interest'):
     property_id=clean(body.get('property'),20).lower()
     if property_id not in ('ebene','amara'):return self.send_json(400,{'error':'Only future residences accept interest'})
     movein=clean(body.get('movein'),10)
     if movein:
      try:date.fromisoformat(movein)
      except ValueError:return self.send_json(400,{'error':'Invalid move-in date'})
     cx.execute('INSERT INTO interests(reference,property,guest,email,movein,message,created_at) VALUES(?,?,?,?,?,?,?)',
       (reference,property_id,guest,email,movein,clean(body.get('message'),1500),utcnow()))
    else:
     message=clean(body.get('message'),1500)
     if len(message)<6:return self.send_json(400,{'error':'Message too short'})
     cx.execute('INSERT INTO enquiries(reference,guest,email,reason,message,created_at) VALUES(?,?,?,?,?,?)',
       (reference,guest,email,clean(body.get('reason'),80),message,utcnow()))
   return self.send_json(201,{'reference':reference,'mode':'DEMO_ONLY','status':'received'})
  if p=='/api/demo/public/request':
   try:
    with connection(self.server.db_path) as cx:
     cx.execute('BEGIN IMMEDIATE')
     item=create_booking(cx,body)
    return self.send_json(201,{'reference':item['reference'],'status':'pending','estimate_xaf':item['estimate_xaf'],'mode':'DEMO_ONLY'})
   except (ValueError,TypeError) as e:return self.send_json(400,{'error':str(e)})
  if p=='/api/demo/pricing/rate':action='pricing:write'
  elif p=='/api/demo/inventory/block':action='inventory:block'
  elif p=='/api/demo/booking/create':action='booking:create'
  elif p=='/api/demo/booking/transition':action='booking:'+clean(body.get('action'),12).replace('checkin','checkin').replace('checkout','checkout')
  elif p=='/api/demo/task/create':action='task:create'
  elif p=='/api/demo/task/update':action='task:update'
  elif p=='/api/demo/maintenance/create':action='maintenance:create'
  elif p=='/api/demo/maintenance/update':action='maintenance:update'
  elif p=='/api/demo/folio/charge':action='folio:charge'
  elif p=='/api/demo/payment/test-settle':action='payment:test-settle'
  else:return self.send_json(404,{'error':'Unknown API endpoint'})
  s=self.guard(action)
  if not s:return
  try:
   with connection(self.server.db_path) as cx:
    cx.execute('BEGIN IMMEDIATE')
    if p=='/api/demo/pricing/rate':
     day=clean(body.get('day'),10);date.fromisoformat(day)
     rate=int(body.get('rate_xaf'))
     if not 1000<=rate<=10000000:raise ValueError('Rate outside permitted demo range')
     reason=clean(body.get('reason'),120)
     if len(reason)<4:raise ValueError('A meaningful reason is required')
     cx.execute('INSERT INTO rate_overrides(day,rate_xaf,reason,updated_at) VALUES (?,?,?,?) ON CONFLICT(day) DO UPDATE SET rate_xaf=excluded.rate_xaf,reason=excluded.reason,updated_at=excluded.updated_at',
       (day,rate,reason,utcnow()))
     out={'id':day,'rate_xaf':rate,'reason':reason}
    elif p=='/api/demo/inventory/block':
     a=clean(body.get('checkin'),10);b=clean(body.get('checkout'),10);nights(a,b)
     if pricing_any_booking_overlap(cx,a,b):raise ValueError('Cannot block dates with an existing reservation')
     reason=clean(body.get('reason'),120)
     if len(reason)<4:raise ValueError('A meaningful reason is required')
     cur=cx.execute('INSERT INTO inventory_blocks(from_date,to_date,reason,created_at) VALUES(?,?,?,?)',(a,b,reason,utcnow()))
     out={'id':cur.lastrowid,'checkin':a,'checkout':b,'reason':reason}
    elif p=='/api/demo/booking/create':out=create_booking(cx,body,s['role'])
    elif p=='/api/demo/booking/transition':
     bid=int(body.get('id'));act=clean(body.get('action'),12)
     room=clean(body.get('room_number'),20)
     if act=='confirm' and room:
      if not valid_room(cx,room):raise ValueError('Choose an available Miague room before confirming')
      b_rec=one(cx,"SELECT * FROM bookings WHERE id=? AND property='MIAGUE'",(bid,))
      if not b_rec:raise LookupError('Reservation not found')
      if room_conflict(cx,room,b_rec['checkin'],b_rec['checkout'],bid):raise ValueError('That room is already assigned for overlapping dates')
      cx.execute("UPDATE bookings SET room_number=? WHERE id=?",(room,bid))
     out=transition(cx,bid,act,s['role'],body.get('early_checkin_confirmed'))
    elif p=='/api/demo/task/create':
     title=clean(body.get('title'),120);room=clean(body.get('room'),32)
     if not title or not room:raise ValueError('Title and room required')
     cur=cx.execute("INSERT INTO tasks(property,room,title,status,created_at) VALUES('MIAGUE',?,?,'open',?)",(room,title,utcnow()))
     out=one(cx,'SELECT * FROM tasks WHERE id=?',(cur.lastrowid,))
    elif p=='/api/demo/task/update':
     tid=int(body.get('id'));state=clean(body.get('status'),24)
     if state not in ('open','in_progress','done'):raise ValueError('Invalid task state')
     cur=cx.execute("UPDATE tasks SET status=? WHERE id=? AND property='MIAGUE'",(state,tid))
     if not cur.rowcount:raise LookupError('Task not found')
     out=one(cx,'SELECT * FROM tasks WHERE id=?',(tid,))
    elif p=='/api/demo/maintenance/create':
     title=clean(body.get('title'),120);room=clean(body.get('room'),32);priority=clean(body.get('priority'),16)
     if not title or not room or priority not in ('low','normal','urgent'):raise ValueError('Invalid maintenance request')
     cur=cx.execute("INSERT INTO maintenance(property,room,title,priority,created_at) VALUES('MIAGUE',?,?,?,?)",(room,title,priority,utcnow()))
     out=one(cx,'SELECT * FROM maintenance WHERE id=?',(cur.lastrowid,))
    elif p=='/api/demo/maintenance/update':
     mid=int(body.get('id'));state=clean(body.get('status'),20)
     if state not in ('open','in_progress','resolved'):raise ValueError('Invalid maintenance state')
     cur=cx.execute("UPDATE maintenance SET status=? WHERE id=? AND property='MIAGUE'",(state,mid))
     if not cur.rowcount:raise LookupError('Maintenance not found')
     out=one(cx,'SELECT * FROM maintenance WHERE id=?',(mid,))
    elif p=='/api/demo/payment/test-settle':
     if os.environ.get('BLUE_OCEAN_ENABLE_SIMULATED_SETTLEMENT') != 'YES':raise ValueError('Test settlement disabled. Set BLUE_OCEAN_ENABLE_SIMULATED_SETTLEMENT=YES for isolated local demo.')
     ref=clean(body.get('reference'),40);transaction_id=clean(body.get('provider_transaction_id'),80)
     if not ref or not transaction_id:raise ValueError('Intent reference and simulated provider transaction id required')
     intent=one(cx,'SELECT * FROM payment_intents WHERE external_reference=?',(ref,))
     if not intent:raise LookupError('Payment intent not found')
     if intent['state']=='paid':
      if intent['provider_transaction_id']!=transaction_id:raise ValueError('Transaction mismatch on already settled payment')
      out=intent
     else:
      if intent['state']!='awaiting_payment':raise ValueError('Intent not eligible')
      cx.execute("UPDATE payment_intents SET state='paid',provider_transaction_id=?,updated_at=? WHERE id=?",(transaction_id,utcnow(),intent['id']))
      out=one(cx,'SELECT * FROM payment_intents WHERE id=?',(intent['id'],))
    else:
     bid=int(body.get('booking_id'));label=clean(body.get('label'),110);amount=int(body.get('amount_xaf'))
     if amount<=0 or amount>5000000 or not label:raise ValueError('Valid positive amount and label required')
     booking=one(cx,"SELECT id FROM bookings WHERE id=? AND property='MIAGUE' AND status IN ('confirmed','checked_in','checked_out')",(bid,))
     if not booking:raise LookupError('Not an eligible booking')
     cur=cx.execute('INSERT INTO charges(booking_id,label,amount_xaf,created_at) VALUES(?,?,?,?)',(bid,label,amount,utcnow()))
     out=one(cx,'SELECT * FROM charges WHERE id=?',(cur.lastrowid,))
    cx.execute('INSERT INTO audit(actor,action,entity,reference,created_at) VALUES(?,?,?,?,?)',(s['role'],action,p,str(out.get('reference',out['id'])),utcnow()))
   return self.send_json(200,{'ok':True,'record':out,'mode':'DEMO_ONLY'})
  except LookupError as e:return self.send_json(404,{'error':str(e)})
  except (ValueError,TypeError,KeyError) as e:return self.send_json(409,{'error':str(e)})


def serve(host='127.0.0.1',port=8765,db=DB_DEFAULT):
 if host not in ('127.0.0.1','localhost','::1'):
  raise SystemExit('SAFETY: demo server refuses non-loopback bind')
 db_path=init_db(db)
 srv=ThreadingHTTPServer((host,port),Handler)
 srv.db_path=db_path
 print(f'Blue Ocean demo local only: http://{host}:{srv.server_port}/experience/ (SQLite {db_path})',flush=True)
 try:srv.serve_forever()
 finally:srv.server_close()

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8765);p.add_argument('--host',default='127.0.0.1');p.add_argument('--db',type=Path,default=DB_DEFAULT)
 args=p.parse_args();serve(args.host,args.port,args.db)
