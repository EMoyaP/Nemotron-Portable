"""Cancelable fixed-loopback inference client, not an arbitrary HTTP proxy."""
import http.client
import json
import socket
import threading
import time

class Cancelled(Exception):pass

def check(cancel,deadline):
    if cancel.is_set():raise Cancelled("Agent cancellation requested.")
    if time.monotonic()>=deadline:raise TimeoutError("Agent inference deadline exceeded.")

def request(path,payload,port,key,cancel,deadline,max_bytes=2*1024*1024):
    check(cancel,deadline)
    conn=http.client.HTTPConnection("127.0.0.1",port,timeout=min(5,max(.01,deadline-time.monotonic())))
    stop=threading.Event()
    watcher=None
    try:
        conn.connect()
        sock=conn.sock
        check(cancel,deadline)
        sock.settimeout(max(.01,deadline-time.monotonic()))
        def watch():
            while not stop.wait(.05):
                if cancel.is_set() or time.monotonic()>=deadline:
                    try:sock.shutdown(socket.SHUT_RDWR)
                    except OSError:pass
                    return
        watcher=threading.Thread(target=watch,daemon=True)
        watcher.start()
        headers={"Content-Type":"application/json","Connection":"close"}
        if key:headers["Authorization"]="Bearer "+key
        conn.request("GET" if payload is None else "POST",path,body=None if payload is None else json.dumps(payload).encode("utf-8"),headers=headers)
        with conn.getresponse() as response:
            if response.status!=200:raise ValueError("Local runtime HTTP "+str(response.status))
            raw=response.read(max_bytes+1)
        check(cancel,deadline)
        if len(raw)>max_bytes:raise ValueError("Local runtime response exceeds limit.")
        return json.loads(raw)
    except (OSError,http.client.HTTPException):
        check(cancel,deadline)
        raise
    finally:
        stop.set()
        conn.close()
        if watcher is not None:watcher.join(timeout=.2)
