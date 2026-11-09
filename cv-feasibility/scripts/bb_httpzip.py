import io, urllib.request, zipfile
class HttpFile(io.RawIOBase):
    def __init__(s, url):
        s.url=url; s.pos=0
        s.size=int(urllib.request.urlopen(urllib.request.Request(url,method="HEAD")).headers["Content-Length"])
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.pos
    def seek(s, off, wh=0):
        s.pos = off if wh==0 else s.pos+off if wh==1 else s.size+off
        return s.pos
    def read(s, n=-1):
        if n<0: n=s.size-s.pos
        if n==0 or s.pos>=s.size: return b""
        end=min(s.pos+n, s.size)-1
        import time
        for k in range(8):
            try:
                r=urllib.request.urlopen(urllib.request.Request(s.url,headers={"Range":f"bytes={s.pos}-{end}"}),timeout=60).read()
                if len(r)==end-s.pos+1: break
            except Exception as e: print("retry",k,e,flush=True)
            time.sleep(3)
        s.pos+=len(r); return r
    def readinto(s,b):
        d=s.read(len(b)); b[:len(d)]=d; return len(d)
def open_zip(url): return zipfile.ZipFile(io.BufferedReader(HttpFile(url), buffer_size=1<<20))
