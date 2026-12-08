"""Explicit identity, not a claim that advertised models pass acceptance."""
import re

MODEL_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,199}")

def validate_id(value):
    if not isinstance(value,str) or not MODEL_ID.fullmatch(value):
        raise ValueError("Invalid local model identifier; configure a simple runtime alias.")
    return value

def advertised_ids(rows):
    if not isinstance(rows,list):raise ValueError("Invalid local model catalog.")
    ids=[]
    for row in rows:
        if not isinstance(row,dict):continue
        value=row.get("id")
        if isinstance(value,str) and MODEL_ID.fullmatch(value) and value not in ids:
            ids.append(value)
    return ids

def require_model(rows,selected):
    selected=validate_id(selected)
    if selected not in advertised_ids(rows):
        raise ValueError("Configured local model is not advertised: "+selected)
    return selected

def catalog(rows,selected):
    selected=validate_id(selected)
    ids=advertised_ids(rows)
    return {"selected":selected,"advertised":ids,"available":selected in ids,
            "selection":"startup_configuration","engine":"llama.cpp-compatible",
            "live_switch_supported":False,"capabilities_verified":False}
