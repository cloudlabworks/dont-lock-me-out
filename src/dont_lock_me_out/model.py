"""The data contract and date rules used by the browser and MCP."""
import datetime as dt
import json
import os
import re
import sqlite3
import sys
import threading
import uuid
from pathlib import Path

KINDS = ("Email", "Password manager", "Phone", "Internet", "Photos", "Cloud", "Domain",
         "Smart home", "Subscription", "Other")
SIGNIN = ("Unknown", "Passkey", "Password + second factor", "Password", "Single sign-on", "Device")
RECOVERY = ("Unknown", "No backup", "Same device", "Spare key", "Offline recovery kit",
            "Trusted contact", "Separate account", "Second device")
OWNERS = ("Me", "Shared", "Trusted person")
FIELDS = {"id","label","kind","owner","signin","recovery","checked","expires","depends"}
REVIEW_DAYS = 90

class Conflict(ValueError):
    """A newer version is available."""

def data_root():
    if sys.platform == "darwin":
        base = Path.home()/"Library/Application Support"
    elif os.name == "nt":
        base = Path(os.getenv("LOCALAPPDATA") or Path.home()/"AppData/Local")
    else:
        base = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")
    return base/"DontLockMeOut"

def date(text):
    if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}',text):
        raise ValueError("Use a calendar date.")
    value = dt.date.fromisoformat(text)
    if not 1900 <= value.year <= 9998:
        raise ValueError("Date outside the supported range.")
    return value

def validate(rows, today=None):
    today = today or dt.date.today()
    if type(rows) is not list or len(rows)>250:
        raise ValueError("Use at most 250 records.")
    ids, names = set(), set()
    for r in rows:
        if type(r) is not dict or set(r)!=FIELDS or any(type(v) is not str for v in r.values()):
            raise ValueError("Unknown fields or invalid record.")
        if not re.fullmatch('[a-f0-9]{32}',r["id"]) or r["id"] in ids:
            raise ValueError("Invalid or duplicate record.")
        ids.add(r["id"])
        name = r["label"]
        if (name != name.strip() or not 1<=len(name)<=48 or not name.isprintable()
            or not name[0].isalnum() or any(not (ch.isalnum() or ch in " -'&()’") for ch in name)
            or re.search(r"\d{5}|[A-Za-z0-9]{24}",name)):
            raise ValueError("Use a short nickname with no address, links, codes or secrets.")
        if name.casefold() in names:
            raise ValueError("Give each service a different nickname.")
        names.add(name.casefold())
        for field,options in (("kind",KINDS),("owner",OWNERS),("signin",SIGNIN),("recovery",RECOVERY)):
            if r[field] not in options:
                raise ValueError("Choose one of the listed options.")
        if r["checked"] and date(r["checked"])>today:
            raise ValueError("A past check cannot be in the future.")
        if r["expires"]:
            date(r["expires"])
    if any(r["depends"] and (r["depends"] not in ids or r["depends"]==r["id"]) for r in rows):
        raise ValueError("Choose an existing, different service as the dependency.")
    return rows

def evaluate(rows, today=None):
    today = today or dt.date.today()
    validate(rows,today)
    links = {r["id"]:r["depends"] for r in rows}
    def chain(start):
        path=[start]
        while (n:=links[path[-1]]):
            if n in path:
                return path,True
            path.append(n)
        return path,False
    paths = {n:chain(n) for n in links}
    result=[]
    for r in rows:
        issues=[]
        def add(level,reason,action):
            issues.append(dict(level=level,reason=reason,action=action))
        end=(date(r["expires"])-today).days if r["expires"] else None
        age=(today-date(r["checked"])).days if r["checked"] else None
        if end is not None and end<=0:
            add(2,"Date passed" if end<0 else "Due today","Check the provider’s current date and renewal status before changing access.")
        if paths[r["id"]][1]:
            add(2,"Circular dependency","Identify a recovery method outside the loop and test it while signed in.")
        if r["recovery"] in RECOVERY[:3]:
            add(2,{"Unknown":"Backup unknown","No backup":"No backup","Same device":"Same device only"}[r["recovery"]],
                "Set up a second way back in that works without the usual device. Keep the current session open.")
        if end is not None and 0<end<=30:
            add(1,f"Due in {end} day"+("s" if end!=1 else ""),"Verify the renewal date and prepare any replacement before the old access ends.")
        if r["signin"]=="Unknown":
            add(1,"Sign-in unknown","Confirm how you normally sign in. Record only the method.")
        if age is None or age>=REVIEW_DAYS:
            add(1,"Check overdue" if age is not None else "Untested",
                "Verify the recovery option while your main session is still open. Then record the test date.")
        if r["depends"] and any(next(t for t in rows if t['id']==p)["recovery"] in RECOVERY[:3] for p in paths[r['id']][0][1:]):
            add(1,"Depends on a gap","Review the recovery method of the linked service too.")
        impact=[n for n,(path,_) in paths.items() if r["id"] in path[1:]]
        result.append(dict(**r,level=max((i["level"] for i in issues),default=0),issues=issues,
                           impact=impact,days=end))
    return sorted(result,key=lambda r:(-r["level"],-len(r["impact"]),r["days"] if r["days"] is not None else 99999999,r["label"].casefold()))

def sample(today=None):
    today=today or dt.date.today()
    def make(i,label,kind,backup,age=None,end=None,dep=0):
        stamp=lambda n:(today+dt.timedelta(days=n)).isoformat()
        return dict(id=f"{i:032x}",label=label,kind=kind,owner="Shared" if i%2==0 else "Me",
                    signin=SIGNIN[(i-1)%5+1],recovery=backup,checked="" if age is None else stamp(-age),
                    expires="" if end is None else stamp(end),depends=f"{dep:032x}" if dep else "")
    return [make(1,"Main inbox","Email","Same device"),make(2,"Family photos","Photos","Second device",18,dep=1),
            make(3,"Home internet","Internet","Offline recovery kit",15,12),make(4,"Front door","Smart home","Spare key",120),
            make(5,"Password vault","Password manager","Spare key",7),make(6,"Family calendar","Cloud","Trusted contact",11,dep=5),
            make(7,"Music plan","Subscription","Separate account",25,45),make(8,"Family domain","Domain","No backup",None,6,1)]

class Store:
    def __init__(self,root,demo=False,readonly=False):
        self.demo,self.readonly=demo,readonly
        self.lock=threading.RLock()
        file=root/'inventory.sqlite3'
        if demo:
            target=":memory:"
        elif readonly:
            if not file.is_file() or file.is_symlink():
                raise ValueError("Start the dashboard first.")
            target=file.resolve().as_uri()+"?mode=ro"
        else:
            root.mkdir(parents=True,exist_ok=True,mode=0o700)
            if root.is_symlink() or file.is_symlink():
                raise ValueError("Use a local private directory.")
            target=str(file)
        self.db=sqlite3.connect(target,uri=readonly and not demo,check_same_thread=False)
        self.db.execute("PRAGMA trusted_schema=OFF")
        if demo or not readonly:
            if not demo and os.name!='nt':
                os.chmod(file,0o600)
            with self.db:
                self.db.execute("CREATE TABLE IF NOT EXISTS inventory (id INTEGER PRIMARY KEY CHECK(id=1), rev INTEGER NOT NULL, entries TEXT NOT NULL)")
                self.db.execute("INSERT OR IGNORE INTO inventory VALUES (1,0,?)",(json.dumps(sample() if demo else []),))
        if readonly:
            self.db.execute("PRAGMA query_only=ON")

    def read(self):
        with self.lock:
            rev,raw=self.db.execute("SELECT rev,entries FROM inventory WHERE id=1").fetchone()
            return rev,validate(json.loads(raw))

    def change(self,cmd):
        if self.readonly or type(cmd) is not dict or set(cmd)!={"op","revision","value"}:
            raise ValueError("Invalid request.")
        with self.lock,self.db:
            self.db.execute("BEGIN IMMEDIATE")
            rev,rows=self.read()
            if type(cmd["revision"]) is not int or rev!=cmd["revision"]:
                raise Conflict("Another tab saved first. Reload and review the changes.")
            value=cmd["value"]
            if cmd["op"]=="save" and type(value) is dict:
                if value.get("id")=="":
                    rows.append(dict(value,id=uuid.uuid4().hex))
                else:
                    index=next((i for i,r in enumerate(rows) if r["id"]==value.get("id")),None)
                    if index is None:raise ValueError("Service unavailable.")
                    rows[index]=value
            elif cmd["op"]=="remove" and type(value) is str:
                if any(r["depends"]==value for r in rows):
                    raise ValueError("Unlink dependent services before removing this one.")
                if not any(r["id"]==value for r in rows):raise ValueError("Service unavailable.")
                rows=[r for r in rows if r["id"]!=value]
            elif cmd["op"]=="restore" and not rows and type(value) is dict and set(value)=={"format","items"} and value["format"]=="dlmo-1":
                rows=value["items"]
            else:
                raise ValueError("Restore requires an empty inventory and a supported export.")
            validate(rows)
            self.db.execute("UPDATE inventory SET rev=rev+1,entries=? WHERE id=1",(json.dumps(rows,ensure_ascii=False),))

    def snapshot(self):
        rev,raw=self.read()
        return {"revision":rev,"demo":self.demo,"today":dt.date.today().isoformat(),"items":evaluate(raw),
                "options":{"kind":KINDS,"owner":OWNERS,"signin":SIGNIN,"recovery":RECOVERY}}
