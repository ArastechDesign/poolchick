import sys, urllib.request, urllib.parse, http.cookiejar
sys.stdout.reconfigure(encoding='utf-8')

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

# Login
data = urllib.parse.urlencode({'username': 'demo', 'password': 'demo123'}).encode()
resp = opener.open('http://127.0.0.1:6060/login', data)

# Follow redirect 
resp = opener.open('http://127.0.0.1:6060/dashboard')
print(f"Dashboard: {resp.status} [{resp.geturl()}]")

# Now try assets
resp = opener.open('http://127.0.0.1:6060/group/1/assets')
content = resp.read().decode('utf-8', errors='replace')
print(f"\nAssets page: {resp.status} [{resp.geturl()}]")
print(f"First 300 chars: {content[:300]}")
