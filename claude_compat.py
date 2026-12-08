"""Read Claude Code project metadata. No hooks or scripts are run on import."""
import json,re
from pathlib import Path
LIMIT=64*1024
CONTEXT=42000

def safe(root, rel):
    if not isinstance(rel,str) or not rel or Path(rel).is_absolute() or ".." in Path(rel).parts:
        raise ValueError("Ruta de proyecto no válida.")
    root=root.resolve()
    target=(root/rel).resolve()
    if not target.is_relative_to(root): raise ValueError("Ruta fuera del proyecto.")
    return target

def read(root, rel, limit=LIMIT):
    p=safe(root,rel)
    if not p.is_file() or p.stat().st_size>limit: raise ValueError("Archivo inexistente o demasiado grande: "+rel)
    return p.read_text(encoding="utf-8-sig")

def project(root, rel):
    root=root.resolve()
    p=root if rel=="." else safe(root,rel)
    if not p.is_dir(): raise ValueError("Carpeta de proyecto inexistente.")
    return p

def projects(root):
    root.mkdir(parents=True,exist_ok=True)
    found=[]
    for rel in ["."]+[p.name for p in sorted(root.iterdir(),key=lambda x:x.name)[:300] if p.is_dir() and not p.is_symlink() and not p.name.startswith(".")]:
        p=project(root,rel)
        if any((p/n).exists() for n in ("CLAUDE.md","AGENTS.md",".claude",".mcp.json")): found.append(rel)
    return found

def frontmatter(text):
    if not text.startswith("---\n"): return {}
    end=text.find("\n---",4)
    if end<0: return {}
    result={}
    for line in text[4:end].splitlines():
        m=re.match(r"^([a-zA-Z][\w-]*):\s*(.*)$",line)
        if m: result[m[1]]=m[2].strip().strip('"').strip("'")
    return result

def markdown_files(p, folder, pattern="*.md"):
    d=safe(p,folder)
    if not d.is_dir(): return []
    out=[]
    for f in d.rglob(pattern):
        if len(out)>=100: break
        if f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(p.resolve()):
            out.append(f.relative_to(p).as_posix())
    return sorted(out)

def config(p):
    path=safe(p,".mcp.json")
    if not path.is_file(): return {}
    value=json.loads(read(p,".mcp.json"))
    servers=value.get("mcpServers") if isinstance(value,dict) else None
    if not isinstance(servers,dict): raise ValueError("mcpServers debe ser un objeto JSON.")
    return {k:v for k,v in servers.items() if isinstance(k,str) and isinstance(v,dict)}

def inventory(p):
    skills=[]
    for path in markdown_files(p,".claude/skills","SKILL.md"):
        info=frontmatter(read(p,path))
        skills.append({"path":path,"name":info.get("name") or Path(path).parent.name,"description":info.get("description","")[:350]})
    rules=[]
    for path in markdown_files(p,".claude/rules"):
        raw=read(p,path)
        conditional=bool(re.search(r"(?m)^paths\s*:",raw.split("\n---",1)[0])) if raw.startswith("---\n") else False
        rules.append({"path":path,"conditional":conditional})
    servers=[]
    for name,value in config(p).items():
        typ=value.get("type","stdio" if "command" in value else "unknown")
        servers.append({"name":name,"type":typ,"supported":typ=="stdio","env_keys":sorted(value.get("env",{})) if isinstance(value.get("env",{}),dict) else []})
    return {"memory":[n for n in ("AGENTS.md","CLAUDE.md",".claude/CLAUDE.md") if safe(p,n).is_file()],
            "skills":skills,"rules":rules,"agents":markdown_files(p,".claude/agents"),
            "commands":markdown_files(p,".claude/commands"),"servers":servers,
            "settings_present":safe(p,".claude/settings.json").is_file()}

def context(p, skill="", references=None):
    info=inventory(p)
    parts=[]
    def add(path): parts.append("### "+path+"\n"+read(p,path))
    for path in info["memory"]: add(path)
    for rule in info["rules"]:
        if not rule["conditional"]: add(rule["path"])
    allowed={v["path"] for v in info["skills"]}
    if skill:
        if skill not in allowed: raise ValueError("Skill no encontrada.")
        add(skill)
    refs=references or []
    if not isinstance(refs,list) or len(refs)>4: raise ValueError("Máximo cuatro referencias.")
    if refs and not skill: raise ValueError("Selecciona una skill para leer referencias.")
    for ref in refs:
        if not isinstance(ref,str) or not safe(p,ref).is_relative_to(safe(p,skill).parent):
            raise ValueError("Referencia fuera de la skill.")
        if Path(ref).suffix.lower() not in (".md",".txt",".json",".yaml",".yml",".csv"):
            raise ValueError("Formato de referencia no admitido.")
        add(ref)
    output="\n\n".join(parts)
    if len(output)>CONTEXT: raise ValueError("Instrucciones demasiado extensas. Reduce el contexto antes de consultar el modelo.")
    return output
