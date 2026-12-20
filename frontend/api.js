const API_BASE = 'http://localhost:5000';
async function api(path, options={}) { const r=await fetch(API_BASE+path,{headers:{'Content-Type':'application/json'},...options}); return r.json(); }
