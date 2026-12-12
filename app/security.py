import hashlib,hmac,ipaddress,socket
from urllib.parse import urlparse

def sign_payload(secret,body):
    return "sha256="+hmac.new(secret.encode(),body,hashlib.sha256).hexdigest()

def safe_webhook_url(url):
    try:
        p=urlparse(url)
        if p.scheme!="https" or not p.hostname: return False
        if p.hostname=="localhost" or p.hostname.endswith(".localhost"): return False
        for item in socket.getaddrinfo(p.hostname,None):
            ip=ipaddress.ip_address(item[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved: return False
        return True
    except Exception: return False
