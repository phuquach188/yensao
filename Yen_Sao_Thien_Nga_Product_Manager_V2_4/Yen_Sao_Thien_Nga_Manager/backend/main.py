from pathlib import Path
import os, json, sqlite3, secrets, hashlib, hmac, time, re, uuid
from typing import Optional
from fastapi import FastAPI, HTTPException, Depends, Header, UploadFile, File, Form
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE=Path(__file__).resolve().parents[1]
DB=BASE/'database'/'products.db'; IMG=BASE/'storage'/'product_images'; FRONT=BASE/'frontend'
IMG.mkdir(parents=True,exist_ok=True)
PIN=os.environ.get('THIENNGA_ADMIN_PIN','123456')
ITER=180000
sessions={}

def pin_hash(pin,salt): return hashlib.pbkdf2_hmac('sha256',pin.encode(),salt,ITER).hex()
def init_db():
    with sqlite3.connect(DB) as c:
        c.execute("CREATE TABLE IF NOT EXISTS products(id TEXT PRIMARY KEY,name TEXT NOT NULL,weight TEXT NOT NULL,price INTEGER NOT NULL,tag TEXT DEFAULT '',image TEXT DEFAULT '',emoji TEXT DEFAULT '📦',flavors TEXT DEFAULT '[]',category TEXT DEFAULT '',updated_at TEXT DEFAULT CURRENT_TIMESTAMP)")
        if c.execute('SELECT COUNT(*) FROM products').fetchone()[0]==0:
            seed=json.loads((BASE/'database'/'seed_products.json').read_text(encoding='utf-8'))
            for p in seed:c.execute('INSERT INTO products(id,name,weight,price,tag,image,emoji,flavors,category) VALUES(?,?,?,?,?,?,?,?,?)',(p['id'],p['name'],p['weight'],p['price'],p.get('tag',''),p.get('image',''),p.get('emoji','📦'),json.dumps(p.get('flavors',[]),ensure_ascii=False),p.get('category','')))
        c.execute("CREATE TABLE IF NOT EXISTS admin_credentials (id INTEGER PRIMARY KEY CHECK(id=1), salt TEXT NOT NULL, hash TEXT NOT NULL)")
        salt=secrets.token_bytes(16)
        c.execute("INSERT OR IGNORE INTO admin_credentials VALUES(1,?,?)",(salt.hex(),pin_hash(PIN,salt)))
        c.commit()
def rows():
    with sqlite3.connect(DB) as c:
        c.row_factory=sqlite3.Row; data=[]
        for r in c.execute('SELECT * FROM products ORDER BY rowid'):
            p=dict(r);p['flavors']=json.loads(p['flavors'] or '[]');p.pop('updated_at',None);data.append(p)
        return data
def admin(authorization:Optional[str]=Header(None)):
    token=(authorization or '').removeprefix('Bearer ').strip()
    expiry=sessions.get(token)
    if not expiry or expiry<time.time(): sessions.pop(token,None);raise HTTPException(401,'Vui lòng đăng nhập lại')
    return True
app=FastAPI(title='Thien Nga Product API')
@app.on_event('startup')
def startup():init_db()
@app.get('/')
def home():return FileResponse(FRONT/'index.html')
@app.get('/admin')
def admin_page():return FileResponse(FRONT/'admin'/'index.html')
app.mount('/images',StaticFiles(directory=IMG),name='images')
@app.get('/api/products')
def get_products():return rows()
@app.post('/api/admin/login')
def login(data:dict):
    pin=str(data.get('pin',''))
    with sqlite3.connect(DB) as c:
        salt,digest=c.execute('SELECT salt,hash FROM admin_credentials WHERE id=1').fetchone()
    if not hmac.compare_digest(pin_hash(pin,bytes.fromhex(salt)),digest):raise HTTPException(401,'Mã PIN không chính xác')
    token=secrets.token_urlsafe(32);sessions[token]=time.time()+8*60*60
    return {'token':token,'expires_in':28800}
@app.post('/api/admin/password')
def change_password(data:dict,_:bool=Depends(admin)):
    old=data.get('current'); new=data.get('new'); confirm=data.get('confirm')
    if not isinstance(old,str) or not isinstance(new,str) or not 8<=len(new)<=128 or new!=confirm or new==old:
        raise HTTPException(400,'Mật khẩu mới phải từ 8 đến 128 ký tự, khác mật khẩu cũ và khớp xác nhận')
    with sqlite3.connect(DB) as c:
        c.execute('BEGIN IMMEDIATE')
        salt,digest=c.execute('SELECT salt,hash FROM admin_credentials WHERE id=1').fetchone()
        if not hmac.compare_digest(pin_hash(old,bytes.fromhex(salt)),digest):raise HTTPException(400,'Mật khẩu hiện tại không đúng')
        salt=secrets.token_bytes(16)
        c.execute('UPDATE admin_credentials SET salt=?,hash=? WHERE id=1',(salt.hex(),pin_hash(new,salt)))
    sessions.clear()
    return {'ok':True}

def save_product(pid,name,weight,price,tag,emoji,category,flavors,image):
    if not name.strip() or not weight.strip():raise HTTPException(400,'Tên và quy cách sản phẩm là bắt buộc')
    try: price=int(price)
    except:raise HTTPException(400,'Giá bán không hợp lệ')
    if price<0:raise HTTPException(400,'Giá bán không được âm')
    with sqlite3.connect(DB) as c:
        old=c.execute('SELECT image FROM products WHERE id=?',(pid,)).fetchone()
        img_url=old[0] if old else ''
        if image and image.filename:
            ext=Path(image.filename).suffix.lower()
            if ext not in ['.jpg','.jpeg','.png','.webp','.gif']:raise HTTPException(400,'Chỉ nhận JPG, PNG, WEBP hoặc GIF')
            content=image.file.read()
            if len(content)>8*1024*1024:raise HTTPException(400,'Ảnh tối đa 8 MB')
            valid_jpeg=content.startswith(bytes.fromhex('ffd8ff'))
            valid_png=content.startswith(bytes.fromhex('89504e470d0a1a0a'))
            valid_other=content.startswith((b'RIFF',b'GIF8'))
            if not (valid_jpeg or valid_png or valid_other):raise HTTPException(400,'Tệp không phải ảnh hợp lệ')
            filename=uuid.uuid4().hex+ext;(IMG/filename).write_bytes(content);img_url='/images/'+filename
        values=(name.strip(),weight.strip(),price,tag.strip(),img_url,emoji.strip() or '📦',json.dumps([x.strip() for x in flavors.split(',') if x.strip()],ensure_ascii=False),category)
        if old:c.execute('UPDATE products SET name=?,weight=?,price=?,tag=?,image=?,emoji=?,flavors=?,category=?,updated_at=CURRENT_TIMESTAMP WHERE id=?',(*values,pid))
        else:c.execute('INSERT INTO products(id,name,weight,price,tag,image,emoji,flavors,category) VALUES(?,?,?,?,?,?,?,?,?)',(pid,*values))
        c.commit()
    return next(p for p in rows() if p['id']==pid)
@app.post('/api/products')
def create(name:str=Form(...),weight:str=Form(...),price:str=Form(...),tag:str=Form(''),emoji:str=Form('📦'),category:str=Form(''),flavors:str=Form(''),image:UploadFile|None=File(None),_:bool=Depends(admin)):
    return save_product(uuid.uuid4().hex[:12],name,weight,price,tag,emoji,category,flavors,image)
@app.put('/api/products/{pid}')
def update(pid:str,name:str=Form(...),weight:str=Form(...),price:str=Form(...),tag:str=Form(''),emoji:str=Form('📦'),category:str=Form(''),flavors:str=Form(''),image:UploadFile|None=File(None),_:bool=Depends(admin)):
    if not any(p['id']==pid for p in rows()): raise HTTPException(404,'Không tìm thấy sản phẩm')
    return save_product(pid,name,weight,price,tag,emoji,category,flavors,image)
@app.delete('/api/products/{pid}')
def delete(pid:str,_:bool=Depends(admin)):
    with sqlite3.connect(DB) as c:
        cur=c.execute('DELETE FROM products WHERE id=?',(pid,));c.commit()
        if not cur.rowcount:raise HTTPException(404,'Không tìm thấy sản phẩm')
    return {'ok':True}

# V2: orders and server-side notifications
from fastapi import BackgroundTasks
from pydantic import BaseModel, Field
from urllib.request import Request, urlopen
from datetime import datetime, timezone

class OrderItem(BaseModel):
    id: str
    flavor: str = ''
    qty: int = Field(ge=1, le=999)
class OrderInput(BaseModel):
    request_id: str = Field(pattern=r'^[a-zA-Z0-9-]{16,80}$')
    customer: str = Field(min_length=1,max_length=120)
    phone: str = Field(min_length=8,max_length=25)
    address: str = Field(default='',max_length=500)
    note: str = Field(default='',max_length=500)
    items: list[OrderItem] = Field(min_length=1,max_length=50)

@app.on_event('startup')
def init_orders():
    with sqlite3.connect(DB) as c:
        c.execute('CREATE TABLE IF NOT EXISTS orders(id TEXT PRIMARY KEY, request_id TEXT UNIQUE, created TEXT, status TEXT, payload TEXT, telegram TEXT)')

def notify_order(oid):
    token=os.getenv('THIENNGA_TELEGRAM_TOKEN','').strip()
    chats=list(dict.fromkeys(x.strip() for x in os.getenv('THIENNGA_TELEGRAM_CHATS','').split(',') if x.strip()))
    with sqlite3.connect(DB) as c:
        row=c.execute('SELECT payload,telegram FROM orders WHERE id=?',(oid,)).fetchone()
    if not row:return
    data=json.loads(row[0]); previous=json.loads(row[1]); results=previous.get('recipients',{})
    if not token or not chats: state={'state':'not_configured','recipients':results}
    else:
        for chat in chats:
            if results.get(chat)=='sent':continue
            try:
                req=Request('https://api.telegram.org/bot'+token+'/sendMessage',data=json.dumps({'chat_id':chat,'text':data['message'][:3900]}).encode(),headers={'Content-Type':'application/json'})
                with urlopen(req,timeout=8) as r:
                    results[chat]='sent' if json.load(r).get('ok') else 'failed'
            except Exception:results[chat]='failed'
        state={'state':'sent' if all(results.get(x)=='sent' for x in chats) else 'failed','recipients':results}
    with sqlite3.connect(DB) as c:c.execute('UPDATE orders SET telegram=? WHERE id=?',(json.dumps(state),oid))

@app.post('/api/orders')
def create_order(data:OrderInput, tasks:BackgroundTasks):
    if not data.customer.strip() or not re.fullmatch(r'[+0-9 ()-]{8,25}',data.phone):raise HTTPException(400,'Thông tin khách hàng không hợp lệ')
    with sqlite3.connect(DB) as c:
        c.execute('BEGIN IMMEDIATE')
        old=c.execute('SELECT id,payload FROM orders WHERE request_id=?',(data.request_id,)).fetchone()
        if old:return {'id':old[0],**json.loads(old[1])}
        catalog={p['id']:p for p in rows()}; items=[]
        for x in data.items:
            p=catalog.get(x.id)
            if not p or (p['flavors'] and x.flavor not in p['flavors']) or (not p['flavors'] and x.flavor):raise HTTPException(400,'Sản phẩm hoặc hương vị đã thay đổi. Vui lòng kiểm tra giỏ hàng.')
            items.append({'name':p['name'],'weight':p['weight'],'flavor':x.flavor,'qty':x.qty,'price':p['price']})
        oid='TN-'+uuid.uuid4().hex[:12].upper(); total=sum(x['qty']*x['price'] for x in items)
        payload={'customer':data.customer.strip(),'phone':data.phone,'address':data.address,'note':data.note,'items':items,'total':total}
        lines=[f"- {x['name']} ({x['weight']}) {x['flavor']} x {x['qty']}: {x['price']*x['qty']:,}đ" for x in items]
        payload['message']='ĐƠN HÀNG '+oid+'\nKhách: '+data.customer+'\nSĐT: '+data.phone+'\nĐịa chỉ: '+data.address+'\n'+'\n'.join(lines)+f'\nTổng: {total:,}đ\nGhi chú: '+data.note
        c.execute('INSERT INTO orders VALUES(?,?,?,?,?,?)',(oid,data.request_id,datetime.now(timezone.utc).isoformat(),'new',json.dumps(payload,ensure_ascii=False),json.dumps({'state':'pending'})))
    tasks.add_task(notify_order,oid)
    return {'id':oid,**payload}

@app.get('/api/admin/orders')
def list_orders(_:bool=Depends(admin)):
    with sqlite3.connect(DB) as c:
        return [{'id':r[0],'created':r[1],'status':r[2],**json.loads(r[3]),'telegram':json.loads(r[4])['state']} for r in c.execute('SELECT id,created,status,payload,telegram FROM orders ORDER BY created DESC')]

@app.patch('/api/admin/orders/{oid}')
def update_order(oid:str,data:dict,_:bool=Depends(admin)):
    status=data.get('status')
    if status not in ['new','confirmed','preparing','shipping','completed','cancelled']:raise HTTPException(400,'Trạng thái không hợp lệ')
    with sqlite3.connect(DB) as c:
        if not c.execute('UPDATE orders SET status=? WHERE id=?',(status,oid)).rowcount:raise HTTPException(404,'Không tìm thấy đơn')
    return {'ok':True}

@app.post('/api/admin/orders/{oid}/retry')
def retry_order(oid:str,tasks:BackgroundTasks,_:bool=Depends(admin)):
    with sqlite3.connect(DB) as c:
        if not c.execute('SELECT 1 FROM orders WHERE id=?',(oid,)).fetchone():raise HTTPException(404,'Không tìm thấy đơn')
    tasks.add_task(notify_order,oid)
    return {'ok':True}


@app.get('/api/admin/orders/export.xlsx')
def export_orders(_:bool=Depends(admin)):
    from io import BytesIO
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    from openpyxl.utils import get_column_letter
    from fastapi.responses import StreamingResponse
    from datetime import timedelta
    wb=Workbook(); ws=wb.active; ws.title='Don hang'
    ws.append(['Mã đơn','Ngày tạo (VN)','Khách hàng','Điện thoại','Địa chỉ','Trạng thái','Sản phẩm','Tổng tiền (VND)','Ghi chú','Telegram'])
    labels={'new':'Đơn mới','confirmed':'Đã xác nhận','preparing':'Đang chuẩn bị','shipping':'Đang giao','completed':'Hoàn thành','cancelled':'Đã hủy'}
    for o in list_orders(True):
        items='; '.join(f"{x['name']} {x['weight']} {x['flavor']} x {x['qty']}" for x in o['items'])
        date=datetime.fromisoformat(o['created']).astimezone(timezone(timedelta(hours=7))).replace(tzinfo=None)
        ws.append([o['id'],date,o['customer'],o['phone'],o['address'],labels.get(o['status'],o['status']),items,o['total'],o['note'],o['telegram']])
        for cell in ws[ws.max_row]:
            if isinstance(cell.value,str): cell.data_type='s'
        ws.cell(ws.max_row,2).number_format='dd/mm/yyyy hh:mm'
        ws.cell(ws.max_row,8).number_format='#,##0'
    for c in ws[1]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='174D43')
    for i,w in enumerate([22,22,25,18,40,22,65,22,40,22],1): ws.column_dimensions[get_column_letter(i)].width=w
    ws.freeze_panes='A2'; ws.auto_filter.ref=ws.dimensions
    out=BytesIO(); wb.save(out); out.seek(0)
    return StreamingResponse(out,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename=orders.xlsx'})
