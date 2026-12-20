import os, uuid, threading, datetime
from dataclasses import dataclass

ESCALATION_MINUTES=int(os.getenv('ESCALATION_MINUTES','1')); REPEAT_MINUTES=int(os.getenv('REPEAT_MINUTES','1'))
LANGS={'en':('en-US','Joanna'),'hi':('hi-IN','Aditi'),'ta':('ta-IN',None)}
FOOD={'before':'before food','after':'after breakfast','none':'whenever'}

def message(language, drug, with_food):
    f=FOOD.get(with_food,'whenever')
    if language=='hi': return f"अम्मा, आपकी {drug} लेने का समय है। इसे {f} लें। फिर बड़े Taken बटन को दबाएं।"
    if language=='ta': return f"அம்மா, உங்கள் {drug} எடுத்துக்கொள்ளும் நேரம். {f} எடுத்துக்கொள்ளுங்கள். பிறகு Taken பொத்தானை அழுத்துங்கள்."
    return f"Amma, it's time for your {drug}. Please take it {f}. Then tap the big Taken button."

class Store:
 def __init__(self): self.patients={}; self.doses={}; self.events={}; self.lock=threading.Lock()
 def add_patient(self,d):
  pid=str(uuid.uuid4()); self.patients[pid]={'id':pid,**d}; return self.patients[pid]
 def add_dose(self,pid,d):
  did=str(uuid.uuid4()); self.doses[did]={'id':did,'patient_id':pid,**d}; return self.doses[did]
 def fire(self,pid,did):
  dose=self.doses[did]; eid=str(uuid.uuid4()); now=datetime.datetime.now(datetime.timezone.utc).isoformat(); ev={'id':eid,'patient_id':pid,'dose_id':did,'drug':dose['drug'],'time':dose['time'],'status':'PENDING','fired_at':now,'language':self.patients[pid].get('language','en'),'text':message(self.patients[pid].get('language','en'),dose['drug'],dose.get('with_food','none')),'audio_url':None,'use_browser_tts':True,'lang_code':LANGS.get(self.patients[pid].get('language','en'),LANGS['en'])[0]}; self.events[eid]=ev
  # Local mock scheduler: repeat, then escalate after configured delays.
  t=threading.Timer(ESCALATION_MINUTES*60, lambda: self.escalate(eid, True)); t.daemon=True; t.start()
  t=threading.Timer((ESCALATION_MINUTES+REPEAT_MINUTES)*60, lambda: self.escalate(eid, False)); t.daemon=True; t.start()
  return ev
 def pending(self,pid): return next((e for e in sorted(self.events.values(),key=lambda x:x['fired_at'],reverse=True) if e['patient_id']==pid and e['status'] in ('PENDING','REPEATED')),None)
 def confirm(self,eid):
  with self.lock:
   e=self.events.get(eid)
   if not e:return None
   if e['status'] in ('PENDING','REPEATED'): e['status']='TAKEN'; e['confirmed_at']=datetime.datetime.now(datetime.timezone.utc).isoformat()
   return e
 def escalate(self,eid,repeat=False):
  e=self.events.get(eid)
  if not e or e['status']=='TAKEN': return e
  if repeat and e['status']=='PENDING': e['status']='REPEATED'; return e
  if e['status']=='REPEATED': e['status']='ESCALATED'; print(f"SNS: Amma hasn't confirmed her {e['time']} tablet")
  return e
store=Store()

# TODO: verify Polly voice availability in the deployment region and fill LANGS voice mapping.
