"""One request per connected Linux Unix socket; trusted listener supplied by host."""
import socket, struct, json
MAX=8192

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError('duplicate key')
        out[k]=v
    return out

def serve_connection(conn, bridge, allowed_uid):
    if type(allowed_uid) is not int or allowed_uid<0: raise ValueError('invalid uid')
    conn.settimeout(2)
    try:
        if conn.family != socket.AF_UNIX: raise PermissionError('local only')
        _,uid,_=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        if uid!=allowed_uid: raise PermissionError('peer denied')
        data=bytearray()
        import time
        deadline=time.monotonic()+2
        while True:
            remaining=deadline-time.monotonic()
            if remaining<=0: raise TimeoutError()
            conn.settimeout(remaining)
            chunk=conn.recv(min(4096,MAX+1-len(data)))
            if not chunk: break
            data.extend(chunk)
            if len(data)>MAX: raise ValueError('oversize')
        request=json.loads(data.decode('utf-8'),object_pairs_hook=unique)
        bridge.dispatch(request)
        result=b'{"status":"completed"}\n'
    except Exception:
        result=b'{"status":"rejected"}\n'
    try:
        conn.settimeout(2); conn.sendall(result)
    except OSError: pass
    finally: conn.close()
