"""Build and runtime checks in disposable Linux containers."""

from __future__ import annotations

from pathlib import Path
import re
import shlex

from . import missions, project


def command(root, cmd, arg):
    if cmd == "/webtest":
        return webtest(root)
    if cmd == "/coverage":
        return "python -m coverage run --branch -m pytest -q && python -m coverage report -m"
    if cmd == "/build":
        if arg:
            path = Path(arg)
            if path.suffix not in {".c", ".cc", ".cpp", ".cxx", ".py", ".js", ".mjs", ".cjs"}:
                raise ValueError("Eine Python-, JavaScript-, C- oder C++-Datei angeben.")
            project.read_bytes(root, arg)
            target = shlex.quote("./" + path.as_posix())
            if path.suffix == ".py":
                return "python -m py_compile " + target
            if path.suffix in {".js", ".mjs", ".cjs"}:
                return "node --check " + target
            return (
                ("cc" if path.suffix == ".c" else "c++")
                + " -Wall -Wextra "
                + target
                + " -o /tmp/check && /tmp/check"
            )
        recipes = {
            "Cargo.toml": "cargo check --offline && cargo clippy --offline && cargo test --offline",
            "CMakeLists.txt": "cmake -S . -B /tmp/out && cmake --build /tmp/out && ctest -E '^$' --test-dir /tmp/out --no-tests=error",
            "package.json": "npm run build && npm test",
            "go.mod": "go test ./...",
            "pyproject.toml": "python -m compileall -q . && python -m pytest -q",
        }
        for file, recipe in recipes.items():
            if (root / file).is_file():
                project.read_bytes(root, file)
                return recipe
        return "python -m pytest -q"
    if cmd == "/debug":
        location, separator, steps = arg.partition(" --steps ")
        if separator and not re.fullmatch(r"[1-9]|1[0-9]|20", steps):
            raise ValueError("1 bis 20 Schritte angeben.")
        name, _, line = location.rpartition(":")
        if not re.fullmatch("[1-9][0-9]{0,5}", line) or not name.endswith(".py"):
            raise ValueError("/debug Datei.py:Zeile")
        if int(line) > len(project.read_file(root, name).splitlines()):
            raise ValueError("Zeile außerhalb der Datei.")
        # One stop, no arbitrary debugger input or interactive shell.
        script = """import sys,runpy,os,re
path=os.path.abspath(sys.argv[1])
remaining=None
def trace(frame,event,arg):
 global remaining
 if event=='line' and os.path.abspath(frame.f_code.co_filename)==path and (remaining is not None or frame.f_lineno==int(sys.argv[2])):
  if remaining is None: remaining=int(sys.argv[3])
  print("Haltepunkt erreicht",frame.f_code.co_name,frame.f_lineno)
  for key,val in list(frame.f_locals.items())[:50]:
   if key.startswith('_') or re.search('password|passwort|secret|token|key|auth|cookie',key,re.I): continue
   print(key,repr(val)[:140] if type(val) in (str,int,float,bool,type(None)) else type(val).__name__)
  if remaining==0: raise SystemExit(0)
  remaining-=1
 return trace
sys.settrace(trace)
runpy.run_path(path,run_name="__main__")
if remaining is None: raise SystemExit("Haltepunkt nicht erreicht")
"""
        return (
            "python -c "
            + shlex.quote(script)
            + " "
            + shlex.quote("./" + Path(name).as_posix())
            + " "
            + line
            + " "
            + (steps or "0")
        )
    if cmd == "/profile":
        if not arg.endswith(".py"):
            raise ValueError("/profile Datei.py")
        project.read_bytes(root, arg)
        script = """import runpy,sys,resource,time,cProfile,pstats
t=time.perf_counter()
p=cProfile.Profile()
try:
 p.runcall(runpy.run_path,sys.argv[1],run_name='__main__')
finally:
 r=resource.getrusage(resource.RUSAGE_SELF)
 pstats.Stats(p).strip_dirs().sort_stats('cumulative').print_stats(12)
 print('Wall s',round(time.perf_counter()-t,4),'CPU s',round(r.ru_utime+r.ru_stime,4),'Peak RSS KiB',r.ru_maxrss)
"""
        return "python -c " + shlex.quote(script) + " " + shlex.quote("./" + Path(arg).as_posix())
    raise ValueError("Prüfbefehl fehlt.")


async def run(job, root, cfg, image, check, cmd):
    result = await missions.run(job, root, cfg, image, check)
    if result != "bestanden":
        return result
    if cmd == "/debug":
        return "Haltepunkt" if "Haltepunkt erreicht" in job.output else "Haltepunkt offen"
    if cmd == "/profile":
        return "Profil erstellt" if "Peak RSS KiB" in job.output else "Profil offen"
    return "Exit 0"


def webtest(root):
    """Start an npm app and run browser checks in the same disposable container."""
    import json

    manifest = json.loads(project.read_file(root, "package.json"))
    scripts = manifest.get("scripts", {})
    action = next((s for s in ("dev", "start") if s in scripts), None)
    if not action:
        raise ValueError("Kein npm dev- oder start-Skript.")
    script = """const {chromium}=require('playwright');
(async()=>{
 const browser=await chromium.launch();
 try {
  let failed=false;
  for (const width of [375,768,1440]){
   const page=await browser.newPage({viewport:{width,height:900}});
   const errors=[];
   page.on('pageerror',e=>errors.push(String(e).slice(0,200)));
   page.on('console',m=>{if(m.type()==='error')errors.push(m.text().slice(0,200))});
   let loaded=false;
   for(let i=0;i<30 && !loaded;i++){
    try {const response=await page.goto('http://127.0.0.1:4173',{timeout:3000});loaded=!!response?.ok()}
    catch{}
    if(!loaded)await new Promise(r=>setTimeout(r,500));
   }
   if(!loaded)throw Error('Dev-Server nicht erreichbar');
   await page.waitForTimeout(500);
   const result=await page.evaluate(()=>({
    overflow:document.documentElement.scrollWidth>innerWidth,
    empty:!document.body.innerText.trim()&&!document.querySelector('img,svg,canvas,video'),
    missingAlt:document.querySelectorAll('img:not([alt])').length,
    missingLabel:[...document.querySelectorAll('button,textarea,select,input:not([type=hidden])')].filter(e=>
      !(e.innerText.trim()||e.labels?.length||e.ariaLabel||e.hasAttribute('aria-labelledby'))).length
   }));
   console.log(JSON.stringify({width,result,errors:errors.slice(0,6)}));
   if(Object.values(result).some(Boolean)||errors.length)failed=true;
   await page.close();
  }
  if(failed)process.exitCode=1;
 } finally {await browser.close()}
})().catch(err=>{console.error(err.message);process.exitCode=1});
"""
    args = (
        " -- --host 127.0.0.1 --port 4173" if any(k in scripts[action] for k in ("vite", "ng serve")) else ""
    )
    return (
        f"HOST=127.0.0.1 PORT=4173 BROWSER=none npm run {action}{args} >/tmp/server.log 2>&1 & "
        "node -e " + shlex.quote(script) + " || { tail -20 /tmp/server.log; exit 1; }"
    )
