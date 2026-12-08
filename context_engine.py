"""Limited path-scoped instructions, no YAML dependency or automatic hook execution."""
from pathlib import Path
import re
import claude_compat as compat

def glob_matches(pattern,path):
    if not isinstance(pattern,str) or not pattern or len(pattern)>180 or any(c in pattern for c in ("\\",":","{","}","[","]","!")):
        return False
    if pattern.startswith("/") or ".." in pattern.split("/"):return False
    parts=pattern.split("/")
    regex=""
    for i,part in enumerate(parts):
        if part=="**":
            regex+=".*" if i==len(parts)-1 else "(?:[^/]+/)*"
        else:
            regex+="".join("[^/]*" if c=="*" else "[^/]" if c=="?" else re.escape(c) for c in part)
            if i<len(parts)-1:regex+="/"
    return bool(re.fullmatch(regex,path))

def rule_patterns(text):
    if not text.startswith("---\n"):return []
    end=text.find("\n---",4)
    if end<0:return []
    lines=text[4:end].splitlines()
    result=[]
    active=False
    for line in lines:
        if re.match(r"^paths\s*:",line):
            active=True
            val=line.split(":",1)[1].strip()
            if val:
                # Single scalar only; deliberately no inline arrays or complex YAML.
                result.append(val.strip("'\""))
            continue
        if active and re.match(r"^\s+-\s+",line):
            result.append(re.sub(r"^\s+-\s+","",line).strip().strip("'\""))
        elif line and not line.startswith(" "):active=False
    return result[:20]

def scoped(project,relative):
    from agent_runtime import safe_file
    safe_file(project,relative)
    rel=Path(relative)
    sources=[]
    for parent in reversed(rel.parents):
        if parent==Path("."):continue
        for name in ("AGENTS.md","CLAUDE.md"):
            path=(parent/name).as_posix()
            p=compat.safe(project,path)
            if p.is_file() and not p.is_symlink():sources.append(path)
    for path in compat.markdown_files(project,".claude/rules"):
        raw=compat.read(project,path)
        if any(glob_matches(p,relative) for p in rule_patterns(raw)):sources.append(path)
    result=[]
    for path in sources:
        raw=compat.read(project,path)
        result.append("### "+path+"\n"+raw)
    full="\n\n".join(result)
    if len(full)>2800:raise ValueError("Scoped instructions exceed 2800 characters; narrow project rules.")
    return {"path":relative,"sources":sources,"instructions":full}

def skill_catalog(project):
    # Descriptions only; explicit load action selects one registered skill.
    return [{"path":s["path"],"name":s["name"],"description":s["description"][:200]} for s in compat.inventory(project)["skills"][:40]]
def suggest_skills(project,query):
    from code_intelligence import terms
    q=terms(query)
    ranked=[]
    for item in skill_catalog(project):
        score=3*len(q & terms(item["name"]))+len(q & terms(item["description"]))
        if score:ranked.append((score,item))
    ranked.sort(key=lambda t:(-t[0],t[1]["path"]))
    return {"matches":[item for _,item in ranked[:5]],"note":"Local lexical suggestions; no skill downloaded or installed."}

def load_skill(project,path):
    if path not in {s["path"] for s in skill_catalog(project)}:
        raise ValueError("Unknown skill.")
    raw=compat.read(project,path)
    if len(raw)>6000:raise ValueError("Skill exceeds dynamic context limit; select a smaller skill/reference explicitly.")
    return {"path":path,"instructions":raw}
