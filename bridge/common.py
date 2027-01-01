"""Fail-closed types and bounded, local-only file operations."""
from pathlib import Path
import os, re, json, stat, hashlib, tempfile, math
from datetime import date, datetime
class Error(ValueError): pass
def need(ok,msg):
    if not ok: raise Error(msg)
def obj(x,keys):
    need(type(x) is dict and set(x)==set(keys.split()),'Missing, unknown or duplicate fields: expected '+keys)
def label(x):
    need(type(x) is str and 1<=len(x)<=160 and x==x.strip() and all(c.isprintable() for c in x),'Expected nonempty printable text (max 160 characters)')
    return x
def ident(x):
    need(type(x) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,63}',x),'Expected a stable identifier made of letters, digits, dot, dash or underscore')
    return x
def day(x):
    need(type(x) is str and re.fullmatch(r'\d{4}-\d{2}-\d{2}',x),'Date must be YYYY-MM-DD')
    try:return date.fromisoformat(x)
    except ValueError:raise Error('Invalid date') from None
def timestamp(x):
    need(type(x) is str and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(Z|[+-]\d{2}:\d{2})',x),'Export timestamp must include seconds and explicit timezone')
    need(x.endswith('Z') or (int(x[-2:])<60 and int(x[-5:-3])<24),'Invalid UTC offset')
    try:return datetime.fromisoformat(x)
    except ValueError:raise Error('Invalid export timestamp') from None
def money(x):
    need(type(x) is str and re.fullmatch(r'-?(?:0|[1-9][0-9]{0,13})(?:\.[0-9]{1,2})?',x),'Amounts must use plain decimal strings with at most two fractional digits')
    a,_,b=x.lstrip('-').partition('.')
    return (-1 if x.startswith('-') else 1)*(int(a)*100+int((b+'00')[:2]))
def fmt(n):return ('-' if n<0 else '')+str(abs(n)//100)+'.'+str(abs(n)%100).zfill(2)
def json_read(b):
    def pairs(p):
        need(len(p)==len(dict(p)),'Duplicate JSON key');return dict(p)
    def finite(v):
        x=float(v);need(math.isfinite(x),'Invalid non-finite number');return x
    def check_chars(v):
        if isinstance(v,str):v.encode('utf-8')
        elif isinstance(v,dict):
            for k,x in v.items():check_chars(k);check_chars(x)
        elif isinstance(v,list):
            for x in v:check_chars(x)
    try:
        text=b.decode('utf-8-sig') if isinstance(b,bytes) else b
        value=json.loads(text,object_pairs_hook=pairs,parse_float=finite,parse_constant=lambda _:need(False,'Invalid JSON constant'))
        check_chars(value);return value
    except Error:raise
    except (UnicodeError,ValueError,RecursionError):raise Error('Invalid or oversized UTF-8 JSON value') from None
def encoded(o):return (json.dumps(o,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def fname(s):
    need(type(s) is str and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._ -]{0,95}',s) and s==s.rstrip('. ') and s.split('.')[0].upper().rstrip() not in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(10)),*(f'LPT{i}' for i in range(10))},'Use a simple file name inside inbox, not a path')
    return s
def local(p):
    p=Path(p).absolute()
    need(not str(p).startswith(('//',chr(92)*2)),'Network/UNC workspace not supported')
    if os.name=='nt':
        import ctypes
        # Windows can map a network share to a drive letter; UNC spelling is not the only remote path.
        drive_type=ctypes.windll.kernel32.GetDriveTypeW(str(p.anchor))
        need(drive_type in (2,3,6),'A physically local workspace drive is required')
    for q in [*reversed(p.parents),p]:
        try:s=q.lstat()
        except FileNotFoundError:continue
        need(not stat.S_ISLNK(s.st_mode) and not getattr(s,'st_file_attributes',0)&0x400,'Linked or redirected workspace paths are not allowed')
    return p
def read(p,maxsize=4_000_000):
    local(p)
    try:
        st=p.stat()
        need(stat.S_ISREG(st.st_mode) and st.st_size<=maxsize,'Expected a bounded regular file')
        with p.open('rb') as f:b=f.read(maxsize+1)
        need(len(b)<=maxsize,'File too large')
        return b
    except OSError:raise Error('Required local file is unavailable') from None
def atomic(p,b):
    local(p)
    with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:
        tmp=Path(f.name)
        try:f.write(b);f.flush();os.fsync(f.fileno())
        except BaseException:tmp.unlink(missing_ok=True);raise
    try:os.replace(tmp,p)
    finally:tmp.unlink(missing_ok=True)
def exclusive(p,b):
    local(p)
    try:
        with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    except FileExistsError:raise Error('Already exists; do not retry or overwrite. Reconcile with prior review.') from None
