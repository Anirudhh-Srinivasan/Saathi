from flask import Flask,request,jsonify
from backend.handlers import api
app=Flask(__name__)
@app.route('/<path:path>',methods=['GET','POST','OPTIONS'])
def route(path):
 r=api({'path':'/'+path,'httpMethod':request.method,'body':request.get_data(as_text=True)})
 return (r['body'],r['statusCode'],r['headers'])
if __name__=='__main__': app.run(port=5000,debug=True)
