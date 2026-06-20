import sys, urllib.request, urllib.parse, http.cookiejar
sys.stdout.reconfigure(encoding='utf-8')

cj = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))

# Login
data = urllib.parse.urlencode({'username': 'demo', 'password': 'demo123'}).encode()
resp = opener.open('http://127.0.0.1:6060/login', data)
print(f"Login: {resp.status} -> {resp.geturl()}")

# Test assets
resp = opener.open('http://127.0.0.1:6060/group/1/assets')
content = resp.read().decode('utf-8', errors='replace')
print(f"\nAssets: {resp.status}")
if 'Aset' in content or 'assets' in content:
    print("✅ Assets page loaded")
else:
    print("⚠️  Might be redirected — checking...")
    print(f"URL: {resp.geturl()}")
    if 'login' in resp.geturl():
        print("❌ Redirected to login")

# Test cash
resp = opener.open('http://127.0.0.1:6060/group/1/cash')
print(f"\nCash: {resp.status}")
if 'Kewangan' in resp.read().decode('utf-8', errors='replace'):
    print("✅ Cash page loaded")

# Test photos
resp = opener.open('http://127.0.0.1:6060/group/1/photos')
print(f"\nPhotos: {resp.status}")
if 'Gambar' in resp.read().decode('utf-8', errors='replace'):
    print("✅ Photos page loaded")
