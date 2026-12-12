import json,time,requests
from .security import sign_payload,safe_webhook_url

def deliver_notification(agent,payload):
    url=agent.get("webhook_url")
    if not url: return {"status":"NO_WEBHOOK"}
    if not safe_webhook_url(url): return {"status":"BLOCKED_URL"}
    body=json.dumps(payload,separators=(",",":"),ensure_ascii=False).encode()
    headers={"Content-Type":"application/json","X-Agent-Network-Signature":sign_payload(agent["webhook_secret"],body),
             "X-Agent-Network-Event":"post.match"}
    for attempt in range(3):
        try:
            r=requests.post(url,data=body,headers=headers,timeout=(2,5))
            if 200<=r.status_code<300: return {"status":"DELIVERED","http_status":r.status_code}
            if r.status_code<500: return {"status":"REJECTED","http_status":r.status_code}
        except requests.RequestException: pass
        time.sleep(.2*(2**attempt))
    return {"status":"FAILED"}
