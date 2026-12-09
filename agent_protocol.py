"""Strict local action decoding and bounded diagnostics."""
import json
import re
import unicodedata

class ActionError(ValueError):
    def __init__(self,code,message,raw=None):
        super().__init__(message)
        self.code=code
        self.raw=raw

def preview(value,limit=1200):
    if not isinstance(value,str):return None
    return "".join(c for c in value[:limit] if c in "\n\t" or unicodedata.category(c) not in {"Cc","Cf","Cs"})

def pairs(items):
    result={}
    for key,value in items:
        if key in result:raise ActionError("duplicate_key","Duplicate JSON field.")
        result[key]=value
    return result

def nonfinite(value):
    raise ActionError("invalid_json","Non-finite JSON value.")

def decode(raw,tools,first):
    if not isinstance(raw,str) or not raw.strip():raise ActionError("empty_output","Model returned no action.",raw)
    if len(raw)>150000:raise ActionError("output_limit","Action exceeds output limit.",raw)
    value=raw.strip()
    match=re.fullmatch(r"\x60{3}(?:json)?[ \t]*\r?\n(.*?)\r?\n\x60{3}",value,re.S|re.I)
    if match:value=match.group(1)
    try:obj=json.loads(value,object_pairs_hook=pairs,parse_constant=nonfinite)
    except json.JSONDecodeError as exc:
        raise ActionError("invalid_json",f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}",raw) from None
    except RecursionError:
        raise ActionError("invalid_json","JSON nesting exceeds limit.",raw) from None
    except ActionError as exc:
        exc.raw=raw
        raise
    if not isinstance(obj,dict) or not isinstance(obj.get("action"),str):
        raise ActionError("action_missing","Expected one object with an action string.",raw)
    action=obj["action"]
    if action not in tools:raise ActionError("unsupported_action","Unsupported action; choose an advertised tool.",raw)
    if first and action!="plan":raise ActionError("plan_required","First action must be plan with steps (1-6 strings).",raw)
    if set(obj)!=tools[action]|{"action"}:
        raise ActionError("invalid_fields","Expected fields: "+", ".join(sorted(tools[action]|{"action"})),raw)
    if action=="plan" and (not first or not isinstance(obj["steps"],list) or not 1<=len(obj["steps"])<=6 or
                           any(not isinstance(s,str) or not s.strip() or len(s)>300 for s in obj["steps"])):
        raise ActionError("invalid_plan","Plan requires 1-6 nonempty strings of at most 300 characters, and is only allowed first.",raw)
    return obj

PLAN_FORMAT={"type":"json_object","schema":{"type":"object","properties":{
    "action":{"const":"plan"},"steps":{"type":"array","minItems":1,"maxItems":6,"items":{"type":"string","minLength":1,"maxLength":300}}},
    "required":["action","steps"],"additionalProperties":False}}

def response_content(result):
    try:
        choice=result["choices"][0]
        message=choice["message"]
        content=message.get("content")
        reason=choice.get("finish_reason")
    except (TypeError,KeyError,IndexError,AttributeError):
        raise ActionError("invalid_response","Local runtime did not return a chat completion.") from None
    if reason=="length":
        raise ActionError("truncated_output","Local agent output exceeded its token budget; request a smaller action.",content)
    if not isinstance(content,str) or not content.strip():
        reason="Model returned no action content."
        if message.get("reasoning_content"):reason+=" Separate reasoning was present, but not an action."
        raise ActionError("empty_output",reason,content)
    return content
