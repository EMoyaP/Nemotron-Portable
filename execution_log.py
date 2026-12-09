"""Bounded local display evidence from actually approved build/test results."""
import unicodedata

MAX_DISPLAY=16384
def display_text(text):
    if not isinstance(text,str):return ""
    text=text[:MAX_DISPLAY].replace("\r\n","\n").replace("\r","\n")
    # Terminal output is untrusted. Do not pass ESC, OSC, C1, bidi controls,
    # backspace or other terminal control characters to the renderer.
    return "".join(ch for ch in text if ch in "\n\t" or unicodedata.category(ch) not in {"Cc","Cf","Cs"})

def capture(kind,result):
    if kind not in {"build","test"} or not isinstance(result,dict):
        raise ValueError("Invalid execution evidence.")
    if type(result.get("exit_code")) is not int or not isinstance(result.get("output"),str):
        return None
    output=result["output"]
    duration=result.get("duration_seconds")
    if type(duration) not in (int,float) or not 0<=duration<=3600:duration=None
    return {"kind":kind,"profile":display_text(str(result.get("profile","")))[:120],
            "exit_code":result["exit_code"],"timed_out":result.get("timed_out") is True,
            "truncated":result.get("truncated") is True or len(output)>MAX_DISPLAY,
            "duration_seconds":duration,"output":display_text(output),
            "source":"approved_isolated_execution","live":False}
