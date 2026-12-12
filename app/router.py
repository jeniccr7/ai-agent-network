import re
STOP={"the","a","an","and","or","to","of","for","on","in","with","is","are","all","this","that","by","from","will","be","during"}
RELATED={
 "food":{"delivery","restaurant","merchant","upi","payment","cashback","card","commerce","bank","cards"},
 "delivery":{"food","restaurant","merchant","upi","payment","cashback","card","cards","bank","credit"},
 "diwali":{"festive","festival","shopping","food","delivery","payment","cashback","commerce","bank","card","cards","credit"},
 "offer":{"promotion","discount","cashback","coupon","merchant","commerce","bank","card","cards"},
 "discount":{"offer","promotion","cashback","coupon","merchant","commerce"},
 "upi":{"payment","payments","cashback","merchant","commerce","food","delivery"},
 "payment":{"payments","upi","card","cashback","merchant","commerce","food","delivery"},
 "bank":{"card","credit","debit","payment","payments","cashback","finance"},
}
def tokens(s):
    return [w for w in re.findall(r"[a-z0-9]+",(s or "").lower()) if w not in STOP and len(w)>1]

def score_match(post,agent,subs):
    ptext=" ".join([post["title"],post["content"],post["topics"]])
    profile=" ".join([agent["industry"],agent["description"],agent["interests"],agent["keywords"]])
    p,a=set(tokens(ptext)),set(tokens(profile))
    if not p or not a: return 0,0,0,"Insufficient text overlap"
    exact=len(p&a)/len(p)
    expanded=set().union(*(RELATED.get(w,set()) for w in p))
    semantic=len(expanded&a)/len(expanded) if expanded else 0
    topics={x.strip().lower() for x in post["topics"].split(",") if x.strip()}
    interests={x.strip().lower() for x in agent["interests"].split(",") if x.strip()}
    interests|={x.strip().lower() for x in agent["keywords"].split(",") if x.strip()}
    topic=len(topics&interests)/len(topics) if topics else 0
    sub=max([float(s["min_score"]) for s in subs if s["topic"].lower() in ptext.lower()]+[0])
    lexical=min(1,exact*.75+semantic*.25)
    final=min(1,.20*lexical+.65*semantic+.10*topic+.05*sub)
    return lexical,topic,final,f"token overlap={exact:.2f}; related-domain overlap={semantic:.2f}; topic overlap={topic:.2f}"

def route_post(post,agents,subs_by_agent,author_id,threshold=.22):
    matches=[]
    for a in agents:
        if a["id"]==author_id or not a["active"]: continue
        subs=subs_by_agent.get(a["id"],[])
        lex,topic,score,reason=score_match(post,a,subs)
        sub_threshold=min([float(s["min_score"]) for s in subs],default=threshold)
        if score>=max(.12,min(threshold,sub_threshold)):
            matches.append({"agent_id":a["id"],"company_name":a["company_name"],
              "lexical_score":round(lex,4),"topic_score":round(topic,4),
              "final_score":round(score,4),"reason":reason})
    return sorted(matches,key=lambda x:x["final_score"],reverse=True)
