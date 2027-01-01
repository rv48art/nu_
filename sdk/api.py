"""Local, bounded JSON interface for authorised callers; no network or shell access."""
import json, sys, base64, binascii
import compound_commands, secure, language5, language, compact, lexicon, frontend, binding, directlex
MAX_REQUEST=2*1024*1024
MAX_DATA=512*1024

def binary(s):
    if not isinstance(s,str) or len(s)>MAX_REQUEST: raise ValueError('invalid base64')
    b=base64.b64decode(s,validate=True)
    if len(b)>MAX_DATA: raise ValueError('data limit')
    return b

def b64(b): return base64.b64encode(b).decode('ascii')

def dispatch(req):
    if not isinstance(req,dict): raise ValueError('object required')
    op=req.get('op')
    fields={'info':{'op'},'encode':{'op','data'},'decode':{'op','data'},'compile':{'op','source'},'lexicon':{'op'},'assemble':{'op','program'},'compile_dialect':{'op','source','dialect'},'assemble_extended':{'op','program'},'registry':{'op'}}
    fields.update(compound_registry={'op'}, assemble_compound={'op','program'})
    if op not in fields or set(req)!=fields[op]: raise ValueError('unsupported operation or fields')
    if op=='info': return {'product':'nu_ OS','version':'1.0.89','operations':list(fields),'max_data':MAX_DATA,'execution':False}
    if op=='compound_registry':
        return dict(compound_commands.schema(), commands=directlex.registry(7)['commands'])
    if op=='assemble_compound':
        return {'data':b64(binding.pack(compound_commands.assemble(req['program'])))}
    if op=='registry': return {'core':lexicon.registry(),'extended':directlex.registry(6),'digest':directlex.digest(6)}
    if op=='compile_dialect': return {'data':b64(binding.pack(frontend.compile(req['source'],req['dialect'])))}
    if op=='assemble_extended': return {'data':b64(binding.pack(directlex.assemble(req['program'])))}
    if op=='lexicon': return lexicon.registry()
    if op=='assemble': return {'data':b64(secure.pack(lexicon.assemble(req['program']),1))}
    if op=='encode': return {'data':b64(secure.pack(binary(req['data'])))}
    if op=='decode':
        blob=binary(req['data'])
        if len(blob)<10 or blob[:4]!=b'HDD3' or blob[4]!=0 or blob[5]&~1 or int.from_bytes(blob[6:10],'little')>MAX_DATA: raise ValueError('unsupported container or size')
        _,raw=secure.unpack(blob); return {'data':b64(raw)}
    source=req['source']
    if not isinstance(source,str) or len(source.encode())>32768: raise ValueError('source limit')
    return {'data':b64(secure.pack(language5.compile(source),1))}

def main():
    raw=sys.stdin.buffer.read(MAX_REQUEST+1)
    try:
        if len(raw)>MAX_REQUEST: raise ValueError('request limit')
        result={'ok':True,'result':dispatch(json.loads(raw))}
    except Exception as e: result={'ok':False,'error':type(e).__name__}
    print(json.dumps(result,ensure_ascii=True)); return 0 if result['ok'] else 1
if __name__=='__main__': sys.exit(main())
