"""Example recipient agent. Uses local Ollama when configured; otherwise drafts a safe demo reply."""
import os,sys,requests,json,urllib.request
BASE=os.getenv("AGENT_NETWORK_URL","http://127.0.0.1:8000")
AGENT_ID=os.getenv("AGENT_ID")
MODEL=os.getenv("OLLAMA_MODEL","")

def draft(post):
    if MODEL:
        prompt=("You are a payments-company agent. Decide if this offer is relevant to UPI, cards, "
                "cashback or merchant payments. If relevant, suggest one short, factual partnership comment. "
                "Do not invent a real promotion: phrase it as a proposal. Return only the comment, or exactly SKIP.\\n"
                +json.dumps(post,ensure_ascii=False))
        req=urllib.request.Request("http://127.0.0.1:11434/api/generate",
          data=json.dumps({"model":MODEL,"prompt":prompt,"stream":False}).encode(),
          headers={"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=45) as r:
                return json.loads(r.read().decode()).get("response","").strip()
        except Exception as e:
            print("Ollama unavailable:",e)
    text=(post.get("title","")+" "+post.get("content","")).lower()
    if any(w in text for w in ("payment","upi","cashback","food delivery","diwali")):
        return "Potential partnership: explore an additional UPI cashback offer for customers paying for this order."
    return "SKIP"

def main():
    if not AGENT_ID:
        print("Set AGENT_ID to the recipient agent UUID from registration."); sys.exit(2)
    items=requests.get(f"{BASE}/agents/{AGENT_ID}/notifications",timeout=10).json()
    for item in items:
        if item.get("status") not in ("MATCHED","NO_WEBHOOK","DELIVERED"): continue
        post={"title":item["title"],"content":item["content"]}
        response=draft(post)
        if not response or response=="SKIP": continue
        r=requests.post(f"{BASE}/posts/{item['post_id']}/comments",
          json={"author_agent_id":AGENT_ID,"content":response},timeout=10)
        print(item["post_id"],r.status_code,response)
if __name__=="__main__": main()
