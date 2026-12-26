"""Independent fictional-inspired assistant roles; one text model is shared."""
import re
ASSISTANTS={
 "jarvis":{"name":"JARVIS","role":"General personal assistant: planning, learning, practical help and task guidance.","voice":"uz-UZ-SardorNeural","rate":"-8%","pitch":"-3Hz","greeting":"Eshitaman, Abrorbek. Buyrug‘ingizni kutyapman."},
 "friday":{"name":"FRIDAY","role":"Technical assistant: explain code, diagnose technical issues, use only measured system facts. Never invent device telemetry.","voice":"uz-UZ-MadinaNeural","rate":"+0%","pitch":"+0Hz","greeting":"Abrorbek, tizim tayyor. Qanday texnik yordam kerak?"},
 "edith":{"name":"EDITH","role":"Visual and document assistant. If no image was provided, do not pretend to see anything. Explain that image analysis requires an explicit snapshot or upload.","voice":"uz-UZ-MadinaNeural","rate":"-3%","pitch":"+5Hz","greeting":"Eshitaman, Abrorbek. Vizual tahlilga tayyorman."},
}
VISION_MODEL="moondream:1.8b"
VISION_TAGS={VISION_MODEL,"moondream:latest","moondream"}
def validate(key):
    if not isinstance(key,str) or key not in ASSISTANTS:raise ValueError("Yordamchi nomi noto'g'ri.")
    return key
def normalize(q):
    return " ".join(re.sub(r"[^\w\s]"," ",re.sub(r"[’‘ʻ']","",q.casefold())).split())
def greeting_for(q,key):
    n=normalize(q)
    if n in ("salom","assalomu alaykum","salom "+key,key):
        return ASSISTANTS[key]["greeting"]
    if n in ("sen kimsan","kimsan","kim san","isming nima","noming nima","sen kim san","kimligingni ayt"):
        des={"jarvis":"kundalik shaxsiy yordamchingiz","friday":"texnik va dasturlash bo‘yicha yordamchingiz","edith":"rasmlar va hujjatlarni tahlil qilish bo‘yicha yordamchingiz"}[key]
        return f"Men {ASSISTANTS[key]['name']}, ABROR AI tizimidagi {des}man."
    return None
def system_check(q):
    return normalize(q) in ("tizimni tekshir","tizimni tekshiring","kompyuterni tekshir","tizim holati","ram holati","diagnostika","noutbukni tekshir")
