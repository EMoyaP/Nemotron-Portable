"""Manual text editing using the existing one-use approval engine. No inference."""
import re
from edits import target
from explorer_engine import directory

def prepare(plans,root,path,content,original_sha256):
    root=directory(root)
    dest=target(root,path)
    # Validate all directory components against explorer exclusions, including
    # prospective new directories; the edit engine checks links again on approval.
    from explorer_engine import EXCLUDED, MAX_DEPTH
    parts=dest.relative_to(root).parts
    if len(parts)>MAX_DEPTH or any(p.lower() in EXCLUDED for p in parts):
        raise ValueError("Ruta excluida del editor.")
    parent=dest.parent
    while parent!=root and not parent.exists():
        parent=parent.parent
    directory(root,parent.relative_to(root).as_posix() if parent!=root else "")
    if original_sha256 is not None and (not isinstance(original_sha256,str) or not re.fullmatch(r"[a-f0-9]{64}",original_sha256)):
        raise ValueError("Huella de edición no válida.")
    return plans.propose(root,path,content,expected_path=path,expected_digest=original_sha256)
