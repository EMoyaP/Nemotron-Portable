"""Bounded local structural index. Python AST + explicitly heuristic other languages."""
import ast
from collections import Counter, defaultdict
from pathlib import PurePosixPath
import posixpath
import re
import time
import threading
import hashlib

MAX_FILES=600
MAX_BYTES=8*1024*1024
LANG={
    ".py":"Python",".pyi":"Python",".js":"JavaScript",".mjs":"JavaScript",".cjs":"JavaScript",
    ".jsx":"JavaScript",".ts":"TypeScript",".tsx":"TypeScript",".vue":"Vue",".svelte":"Svelte",
    ".java":"Java",".kt":"Kotlin",".kts":"Kotlin",".cs":"C#",".fs":"F#",".fsx":"F#",
    ".go":"Go",".rs":"Rust",".c":"C",".h":"C/C++",".cpp":"C++",".cc":"C++",".cxx":"C++",
    ".hpp":"C++",".swift":"Swift",".dart":"Dart",".php":"PHP",".rb":"Ruby",".lua":"Lua",
    ".r":"R",".scala":"Scala",".sh":"Shell",".ps1":"PowerShell",".sql":"SQL",
    ".html":"HTML",".css":"CSS",".scss":"SCSS",".xml":"XML",".json":"JSON",".yaml":"YAML",
    ".yml":"YAML",".toml":"TOML",".gradle":"Gradle",".csproj":"MSBuild",".sln":"MSBuild",
    ".md":"Markdown",".proto":"Protocol Buffers",".graphql":"GraphQL",".gql":"GraphQL",
    ".ex":"Elixir",".exs":"Elixir",".zig":"Zig",".hs":"Haskell"
}
MANIFESTS={"package.json":"Node.js","tsconfig.json":"TypeScript","pyproject.toml":"Python",
    "requirements.txt":"Python","pom.xml":"Maven","build.gradle":"Gradle","build.gradle.kts":"Gradle",
    "Cargo.toml":"Rust/Cargo","go.mod":"Go","composer.json":"PHP/Composer","Gemfile":"Ruby",
    "pubspec.yaml":"Dart/Flutter","CMakeLists.txt":"CMake","Makefile":"Make","Dockerfile":"Docker",
    "Package.swift":"Swift","mix.exs":"Elixir","deno.json":"Deno","angular.json":"Angular",
    "vite.config.ts":"Vite","next.config.js":"Next.js","next.config.mjs":"Next.js"}
SYMBOL=re.compile(r"^\s*(?:(?:export|default|public|private|protected|internal|static|abstract|final|async|pub|open|override|sealed|partial|virtual|unsafe)\s+)*(?:class|interface|enum|struct|trait|record|function|func|fn|fun|def|module|namespace|type|protocol|extension|impl)\s+([A-Za-z_$][\w$]*)")
JS_IMPORT=re.compile(r"(?:\bfrom\s+|\bimport\s*|\brequire\s*\(\s*|\bimport\s*\(\s*)['\"]([^'\"]+)['\"]")
WORDS=re.compile(r"[A-Za-z_][A-Za-z_0-9]{1,63}")
def terms(text):
    return set(w.casefold() for w in WORDS.findall(text))
def extract(path,text):
    lang=LANG.get(PurePosixPath(path).suffix.lower(),"Other")
    symbols=[]
    imports=[]
    mode="heuristic"
    if lang=="Python":
        try:
            root=ast.parse(text)
            mode="python_ast"
            for n in ast.walk(root):
                if isinstance(n,(ast.ClassDef,ast.FunctionDef,ast.AsyncFunctionDef)):
                    symbols.append({"name":n.name,"line":n.lineno})
                elif isinstance(n,ast.Import):
                    imports.extend(a.name for a in n.names)
                elif isinstance(n,ast.ImportFrom):
                    prefix="."*n.level+(n.module or "")
                    if n.module:imports.append(prefix)
                    # from . import foo and from pkg import submodule
                    imports.extend(prefix+("" if prefix.endswith(".") or not prefix else ".")+a.name for a in n.names if a.name!="*")
        except (SyntaxError,ValueError,RecursionError):
            mode="unparsed"
    else:
        for i,line in enumerate(text.splitlines(),1):
            m=SYMBOL.match(line)
            if m:symbols.append({"name":m.group(1),"line":i})
            if lang in {"JavaScript","TypeScript","Vue","Svelte"}:
                imports.extend(JS_IMPORT.findall(line))
    return {"path":path,"language":lang,"parser":mode,
            "symbols":symbols[:30],"imports":list(dict.fromkeys(imports))[:40]}
def normalized(path):
    value=posixpath.normpath(path)
    return value if value!=".." and not value.startswith("../") and not value.startswith("/") else ""
def candidates(path,lang,imp):
    parent=posixpath.dirname(path)
    if lang=="Python":
        level=len(imp)-len(imp.lstrip("."))
        name=imp[level:].replace(".","/")
        if level:
            base=parent
            for _ in range(level-1):base=posixpath.dirname(base)
            roots=[posixpath.join(base,name)]
        else:
            roots=[name,"src/"+name]
        return [normalized(r+s) for r in roots for s in (".py","/__init__.py")]
    if lang in {"JavaScript","TypeScript","Vue","Svelte"} and imp.startswith(("./","../")):
        stem=normalized(posixpath.join(parent,imp))
        if not stem:return []
        out=[stem]
        for ext in (".ts",".tsx",".js",".jsx",".mjs",".cjs",".vue",".svelte"):
            out.extend((stem+ext,stem+"/index"+ext))
        return out
    return []
class CodeIndex:
    def __init__(self,project):
        self.project=project
        self.entries={}
        self.vocab={}
        self.links=defaultdict(set)
        self.reverse=defaultdict(set)
        self.manifests=[]
        self.partial=False
        self.built=0
        self.lock=threading.RLock()
        self.parsed={}
        self.refreshes=0
        self.reused=0
    def refresh(self):
        with self.lock:self._refresh()
    def _refresh(self):
        from agent_runtime import list_files,read_file
        self.entries.clear();self.vocab.clear();self.links.clear();self.reverse.clear();self.manifests.clear()
        total=0
        self.partial=False
        next_parsed={}
        self.reused=0
        for path in list_files(self.project):
            if len(self.entries)>=MAX_FILES:
                self.partial=True
                break
            try:text=read_file(self.project,path)
            except (OSError,ValueError,UnicodeError):continue
            total+=len(text.encode("utf-8"))
            if total>MAX_BYTES:
                self.partial=True
                break
            digest=hashlib.sha256(text.encode("utf-8")).digest()
            previous=self.parsed.get(path)
            if previous and previous[0]==digest:
                _,item,vocabulary=previous
                self.reused+=1
            else:
                item=extract(path,text)
                vocabulary=(terms(path.replace("/"," ").replace("."," ")),
                    terms(" ".join(s["name"] for s in item["symbols"])),terms(text[:12000]))
            next_parsed[path]=(digest,item,vocabulary)
            self.entries[path]=item
            self.vocab[path]=vocabulary
            name=PurePosixPath(path).name
            if name in MANIFESTS:self.manifests.append({"path":path,"technology":MANIFESTS[name]})
            elif name.endswith(".csproj"):self.manifests.append({"path":path,"technology":".NET"})
        for path,item in self.entries.items():
            for imp in item["imports"]:
                possible=[p for p in candidates(path,item["language"],imp) if p in self.entries and p!=path]
                # ambiguous resolution is not an edge
                if len(set(possible))==1:
                    target=possible[0]
                    self.links[path].add(target);self.reverse[target].add(path)
        self.parsed=next_parsed
        self.refreshes+=1
        self.built=time.monotonic()
    def ensure(self):
        if not self.built or time.monotonic()-self.built>15:self.refresh()
    def invalidate(self):
        with self.lock:self.built=0
    def overview(self):
        with self.lock:return self._overview()
    def _overview(self):
        self.ensure()
        languages=Counter(i["language"] for i in self.entries.values())
        # Preserve evidence that map entries are limited and not a complete compiler graph.
        return {"indexed_files":len(self.entries),"resolved_import_edges":sum(map(len,self.links.values())),
            "languages":dict(languages.most_common(12)),"manifest_hints":self.manifests[:12],
            "partial_or_bounded":True,"budget_hit":self.partial,"refreshes":self.refreshes,"reused_parses":self.reused,
            "note":"Python AST; other symbol extraction is heuristic. Import links only for resolvable local Python/JS/TS paths; not a call graph.",
            "map":[{"path":p,"symbols":i["symbols"][:4]} for p,i in list(self.entries.items())[:12]]}
    def query(self,query):
        with self.lock:return self._query(query)
    def _query(self,query):
        self.ensure()
        q=terms(query)
        scored=[]
        for path,(p,s,t) in self.vocab.items():
            score=8*len(q&p)+10*len(q&s)+len(q&t)
            if query.casefold() in path.casefold():score+=12
            if score:scored.append((score,path))
        scored.sort(key=lambda x:(-x[0],x[1]))
        hits=[]
        for score,path in scored[:5]:
            item=self.entries[path]
            hits.append({"path":path,"language":item["language"],"parser":item["parser"],
                "symbols":item["symbols"][:4],"imports":sorted(self.links[path])[:4],
                "imported_by":sorted(self.reverse[path])[:4],"score":score})
        return {"query":query,"hits":hits,"indexed_files":len(self.entries),
                "note":"Bounded lexical ranking and local import links; reread current source before editing."}

    def impact(self,path):
        with self.lock:
            self.ensure()
            if path not in self.entries:raise ValueError("File absent from bounded index.")
            seen={path}
            frontier=[path]
            for _ in range(3):
                following=[]
                for p in frontier:
                    for q in sorted(self.reverse.get(p,())):
                        if q not in seen and len(seen)<41:
                            seen.add(q);following.append(q)
                frontier=following
            hits=sorted(seen-{path})
            tests=[p for p in sorted(seen) if any(x in p.lower().split("/") for x in ("tests","test","__tests__")) or re.search(r"(^|/)(test_|.*[.]test[.]|.*[.]spec[.])",p,re.I)]
            return {"path":path,"possible_dependents":hits[:30],"test_candidates":tests[:12],
                    "note":"Bounded reverse import graph, depth 3; candidates only, not coverage. Run broader tests if uncertain."}
