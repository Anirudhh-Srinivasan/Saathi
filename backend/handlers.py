import json, os
from .core import store, ESCALATION_MINUTES, REPEAT_MINUTES

def resp(code,body): return {'statusCode':code,'headers':{'Content-Type':'application/json','Access-Control-Allow-Origin':'*'},'body':json.dumps(body)}
def body(event): return json.loads(event.get('body') or '{}')
def api(event,context=None):
 p=event.get('path',''); method=event.get('httpMethod',event.get('requestContext',{}).get('http',{}).get('method','GET')); parts=[x for x in p.split('/') if x]
 try:
  if method=='POST' and parts==['patients']: return resp(201,store.add_patient(body(event)))
  if len(parts)>=2 and parts[0]=='patients' and method=='POST' and parts[-1]=='doses': return resp(201,store.add_dose(parts[1],body(event)))
  if len(parts)>=3 and parts[0]=='patients' and parts[2]=='doses' and method=='GET': return resp(200,[d for d in store.doses.values() if d['patient_id']==parts[1]])
  if len(parts)>=4 and parts[0]=='patients' and parts[2]=='doses' and parts[4:] == ['fire'] and method=='POST': return resp(200,store.fire(parts[1],parts[3]))
  if len(parts)==3 and parts[0]=='patients' and parts[2]=='pending': return resp(200,store.pending(parts[1]) or {})
  if len(parts)==3 and parts[0]=='events' and parts[2]=='confirm' and method=='POST': return resp(200,store.confirm(parts[1]) or {})
  if len(parts)==3 and parts[0]=='patients' and parts[2]=='dashboard': return resp(200,[e for e in store.events.values() if e['patient_id']==parts[1]])
  return resp(404,{'error':'not found'})
 except Exception as e:return resp(400,{'error':str(e)})
def escalation(event,context=None): return store.escalate(event.get('event_id'),event.get('repeat',False))
