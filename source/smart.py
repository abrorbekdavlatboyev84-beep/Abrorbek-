"""Deterministic, lightweight offline tools and local text retrieval for ABROR AI 4."""
import ast, datetime, math, operator, re, hashlib

STYLES = {
    "talk": "Be a natural conversational partner: respond directly in 1–4 clear sentences, then one relevant question only if useful. Do not start every answer with a greeting.",
    "quick": "Give the essential answer directly, usually 2–5 distinct sentences.",
    "study": "Teach a beginner step by step. Explain the idea, give one correct example and a short practice question.",
    "code": "For programming tasks, give working minimal code in a fenced block, explain key lines briefly, and mention assumptions. Never claim to execute code.",
}
CALC_PREFIX=re.compile(r"^(?:hisobla(?:ng)?|hisoblab ber)\s*[: ]\s*(.+)$",re.I)
MATH_OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Pow:operator.pow}
SAFE_FUNCS={"sqrt":math.sqrt,"sin":math.sin,"cos":math.cos,"tan":math.tan,"log":math.log10,"ln":math.log,"abs":abs,"round":round}
def calculate(expression):
    """A bounded expression evaluator. Never eval/exec or execute arbitrary Python."""
    if not isinstance(expression,str) or not 1<=len(expression)<=150:
        raise ValueError("Ifoda 150 belgigacha bo'lishi kerak.")
    expression=expression.strip().replace("×","*").replace("÷","/").replace("−","-").replace("^","**").replace(",",".")
    # x percent of y via a simple, explicit grammar.
    expr=re.fullmatch(r"([+-]?\d+(?:\.\d+)?)\s*%\s*(?:of|i|ini)\s*([+-]?\d+(?:\.\d+)?)",expression,re.I)
    if expr:expression=f"({expr[1]}/100)*({expr[2]})"
    try:tree=ast.parse(expression,mode="eval")
    except (SyntaxError,ValueError,RecursionError) as e:raise ValueError("Matematik ifoda tushunilmadi.") from e
    if len(list(ast.walk(tree)))>75:raise ValueError("Ifoda juda murakkab.")
    def checked(v):
        if type(v) not in (int,float) or abs(v)>1e100 or not math.isfinite(v):raise ValueError("Natija ruxsat etilgan diapazondan tashqarida.")
        return v
    def visit(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):return checked(n.value)
        if isinstance(n,ast.Name) and n.id in ("pi","e"):return math.pi if n.id=="pi" else math.e
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,(ast.UAdd,ast.USub)):
            v=visit(n.operand);return v if isinstance(n.op,ast.UAdd) else -v
        if isinstance(n,ast.BinOp) and type(n.op) in MATH_OPS:
            a,b=visit(n.left),visit(n.right)
            if isinstance(n.op,ast.Pow) and (abs(b)>100 or abs(a)>1e10):raise ValueError("Daraja yoki asos juda katta.")
            return checked(MATH_OPS[type(n.op)](a,b))
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in SAFE_FUNCS and len(n.args)==1 and not n.keywords:
            return checked(SAFE_FUNCS[n.func.id](visit(n.args[0])))
        raise ValueError("Faqat matematik sonlar, amallar va ruxsat etilgan funksiyalar.")
    try:v=visit(tree.body)
    except (ArithmeticError,ValueError,OverflowError,TypeError) as e:raise ValueError(str(e) if isinstance(e,ValueError) else "Hisoblash xatosi: nolga bo'lish yoki noto'g'ri argument.") from e
    return format(v,".12g") if type(v)==float else str(v)

def norm(s):
    return " ".join(re.sub(r"[^\w\s]"," ",re.sub(r"[’‘ʻ’`']","",s.casefold())).split())

def wants_detail(q):
    return bool(re.search(r"\b(batafsil|to'liq|toliq|qadam|bosqichma|kod|misol|jadval|reja|davom|tushuntir)\b",norm(q)))

def conversation_answer(q,old):
    """Only exact, unambiguous conversational phrases use this fast path."""
    n=norm(q)
    responses={
      "qandaysan":"Yaxshiman, Abrorbek! Sizning ishlaringiz qanday?",
      "qalaysan":"Yaxshiman, Abrorbek! Bugun nimalar bilan bandsiz?",
      "rahmat":"Arzimaydi, Abrorbek! Yana yordam kerak bo‘lsa, ayting.",
      "katta rahmat":"Marhamat! Sizga yordam berganimdan xursandman.",
      "xayr":"Xayr, Abrorbek! Yana ko‘rishguncha.",
      "meni ismim nima":"Ismingiz Abrorbek.",
      "mening ismim nima":"Ismingiz Abrorbek.",
    }
    if n in responses:return responses[n]
    if n in ("oldingi savolim nima","oxirgi savolim nima","nima deb soradim"):
        m=next((m for m in reversed(old) if m.get("role")=="user"),None)
        return "Oxirgi savolingiz: "+m["content"] if m else "Hali bu suhbatda oldingi savol yo‘q."
    if n in ("oxirgi javobni takrorla","oldingi javobni takrorla"):
        m=next((m for m in reversed(old) if m.get("role")=="assistant"),None)
        return m["content"][:18000] if m else "Hali bu suhbatda javob yo‘q."
    return None

def offline_answer(question,state):
    m=CALC_PREFIX.match(question.strip())
    if m:
        try:return f"**Natija:** {calculate(m[1])}\n\nIfoda: {m[1]}\n\nLokal kalkulyator hisob-kitobi."
        except ValueError as e:return f"Hisoblash xatosi: {e}\nMasalan: Hisobla: (125 + 75) / 4"
    n=norm(question)
    if n in ("bugungi vazifalar","vazifalarim","rejalarim","eslatmalarim","qolgan vazifalar"):
        tasks=[t for t in state.get("tasks",[]) if not t.get("done")]
        if n=="bugungi vazifalar":
            today=datetime.date.today().isoformat();tasks=[t for t in tasks if (t.get("due") or "").startswith(today)]
        if not tasks:return "Hozir bu ro‘yxatda bajarilmagan vazifalar yo‘q."
        tasks=sorted(tasks,key=lambda t:t.get("due") or "9999")
        return "### Bajarilmagan vazifalar\n"+"\n".join(f"- {t['title']} — {(t.get('due') or 'muddat belgilanmagan').replace('T',' ')}" for t in tasks[:20])+(f"\n\nYana {len(tasks)-20} ta vazifa bor. Reja bo‘limini oching." if len(tasks)>20 else "")
    if n in ("xotiram","nimalarni eslaysan","men haqimda nimalarni bilasan"):
        if not state.get("prefs",{}).get("memory",True):return "Shaxsiy xotiradan foydalanish o‘chirilgan. Xotira bo‘limida yoqishingiz mumkin."
        notes=state.get("memories",[])
        return ("### Saqlangan xotiralar\n"+"\n".join(f"- {m['text']}" for m in notes[-12:])) if notes else "Xotira bo‘sh. Masalan, «Eslab qol: Men Python o‘rganaman» deb yozing."
    if n in ("qanday buyruqlar bor","buyruqlar","yordam"):
        return "### Tezkor buyruqlar\n- Hisobla: (125 + 75) / 4\n- Bugungi vazifalar\n- Xotiram\n- Eslab qol: Men Python o‘rganaman\n- Eslatma: Ertaga darsga tayyorlanish\n- Kalkulyatorni och\n- Soat necha\n\nWindows dasturlarini ochish va xotiraga yozish oldidan tasdiq so‘raladi."
    return None

# Small corpus: lexical retrieval, not a separate embedding model, no network.
STOP=set("nima qanday haqida bormi menga bilan uchun qaysi qayerda ber ayt izohla tushuntir top hujjat ichida nechta malumot kerak nima degani boʻyicha boyicha the and from what about give find".split())
def tokens(s):
    return [w for w in re.findall(r"[^\W_]+",norm(s)) if len(w)>=2 and w not in STOP]
def terms(s):
    return set(tokens(s))
def get_chunks(text):
    """Return bounded overlapping text windows with stable excerpt numbers."""
    chunks=[];start=0
    while start<len(text) and len(chunks)<120:
        end=min(len(text),start+850)
        if end<len(text):
            cut=max(text.rfind("\n",start+420,end),text.rfind(" ",start+620,end))
            if cut>start+400:end=cut
        piece=text[start:end].strip()
        if piece:chunks.append((len(chunks)+1,piece))
        if end>=len(text):break
        start=max(start+1,end-100)
    return chunks
def retrieve(documents,query,limit=4,max_chars=2600):
    words=terms(query)
    if not words:return []
    hits=[]
    for d in documents:
        namewords=terms(d["name"])
        for idx,part in get_chunks(d["text"]):
            pt=terms(part)
            # Favor matching content. A filename match is useful but weaker.
            match=words&pt
            score=3*len(match)+len(words&namewords)
            if not match and not words&namewords:continue
            if len(words)>1 and len(match)>1:score+=1
            hits.append((score,d,idx,part))
    hits.sort(key=lambda h:(-h[0],h[1]["name"],h[2]))
    result=[];used=0
    for score,d,idx,part in hits:
        if len(result)>=limit or used>=max_chars:break
        # Avoid redundant overlapping copies of essentially identical excerpt.
        if any(r["id"]==d["id"] and len(terms(r["text"]) & terms(part)) / max(1,len(terms(part)))>.85 for r in result):continue
        avail=max_chars-used
        if avail<180:break
        part=part[:avail]
        result.append({"id":d["id"],"name":d["name"],"chunk":idx,"text":part})
        used+=len(part)+len(d["name"])+30
    return result
def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
