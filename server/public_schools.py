"""Public school links: published catalog first, canonical class creation at checkout."""
import hashlib,json,re,time,unicodedata,uuid
from datetime import datetime,timezone
import public_directory,parent_mutations,studio_public_catalog

def class_key(name):
 text=unicodedata.normalize('NFKC',name).casefold().translate(str.maketrans('abcehkmoptxy','авсенкмортху'))
 return re.sub(r'[\s._–—-]+','',text)

def route(r,c,path,a):
 parts=path.strip('/').split('/');a.fail(len(parts) not in (3,4) or parts[:2]!=['public','schools'],404,'Ссылка школы недействительна')
 pid=a.identifier(parts[2]);is_create=len(parts)==4 and parts[3]=='classes'
 a.fail((not is_create and (len(parts)!=3 or r.method!='GET')) or (is_create and r.method!='POST'),405,'Метод не поддерживается')
 c.execute('BEGIN IMMEDIATE')
 record=c.execute("SELECT scope,data FROM sync_records WHERE store='projects' AND id=? AND data IS NOT NULL",(pid,)).fetchone()
 a.fail(not record or record['scope']!=pid,404,'Школа недоступна')
 value=json.loads(record['data']);a.fail(not public_directory.active(value),404,'Приём заявок школы закрыт')
 projects,groups=public_directory.project_roster(c,a)
 def result(group):return {key:group[key] for key in ('id','name','token')}
 if not is_create:
  return {**studio_public_catalog.payload(c),'school':{'id':pid,'name':str(value.get('name') or 'Школа'),'city':str(value.get('city') or '')},'classes':[result(g) for g in groups.values() if g['projectId']==pid]}
 b=r.json();name=a.text(b.get('name'),60);key=class_key(name);a.fail(not key or len(key)>50,400,'Укажите название класса')
 request_key=a.identifier(b.get('requestKey'))
 c.execute('CREATE TABLE IF NOT EXISTS public_school_receipts(school_id TEXT,key TEXT,name_key TEXT,result TEXT,PRIMARY KEY(school_id,key))')
 rate='school-class:'+hashlib.sha256((r.e.get('REMOTE_ADDR','')+'|'+pid).encode()).hexdigest();now=time.time()
 previous=c.execute('SELECT * FROM attempts WHERE key=?',(rate,)).fetchone()
 a.fail(previous and previous['until']>now and previous['count']>=60,429,'Слишком много запросов. Повторите позже')
 c.execute('INSERT OR REPLACE INTO attempts VALUES(?,?,?)',(rate,previous['count']+1 if previous and previous['until']>now else 1,now+3600))
 receipt=c.execute('SELECT * FROM public_school_receipts WHERE school_id=? AND key=?',(pid,request_key)).fetchone()
 if receipt:
  a.fail(receipt['name_key']!=key,409,'Запрос уже использован для другого класса')
  saved=json.loads(receipt['result']);a.fail(saved['class']['id'] not in groups,404,'Приём заявок класса закрыт');return saved
 matches=[]
 for row in c.execute("SELECT id,data FROM sync_records WHERE store='classes' AND scope=? AND data IS NOT NULL",(pid,)):
  entry=json.loads(row['data'])
  if entry.get('projectId')==pid and class_key(str(entry.get('name','')))==key:matches.append(row['id'])
 if matches:
  available=next((groups[cid] for cid in matches if cid in groups),None)
  a.fail(not available,409,'Такой класс уже есть, но приём заявок закрыт. Обратитесь к фотографу')
  response={'class':result(available),'existing':True}
 else:
  cid='public-class-'+uuid.uuid4().hex;year=datetime.now(timezone.utc).year-(datetime.now(timezone.utc).month<8)
  parent_mutations.write_record(c,'classes',cid,pid,{'id':cid,'projectId':pid,'name':name,'academicYear':f'{year}/{year+1}','createdAt':datetime.now(timezone.utc).isoformat(),'studioStatus':'active','createdFrom':'public-school-link'})
  _,groups=public_directory.project_roster(c,a);response={'class':result(groups[cid]),'existing':False}
 c.execute('INSERT INTO public_school_receipts VALUES(?,?,?,?)',(pid,request_key,key,json.dumps(response,ensure_ascii=False)))
 return response
