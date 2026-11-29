import requests

base = 'http://127.0.0.1:5500'
api = 'http://127.0.0.1:8000'

print('=== Frontend Pages ===')
for page in ['index.html', 'landing.html', 'about.html', 'get-started.html', 'search.html', 'results.html', 'history.html', 'settings.html']:
    r = requests.get(base + '/' + page, timeout=10)
    print(f'{page}: {r.status_code} ({len(r.text)} bytes)')

print()
print('=== API Proxies ===')
r = requests.get(base + '/health', timeout=5)
print(f'/health: {r.status_code}')

r = requests.get(base + '/v2/providers', timeout=5)
print(f'/v2/providers: {r.status_code}')

r = requests.post(base + '/v2/search/hybrid', json={'idea': 'IoT crop detection', 'top_k': 3, 'mode': 'auto'}, timeout=15)
print(f'/v2/search/hybrid: {r.status_code}')

r = requests.post(base + '/v2/enhance/multi', json={'idea': 'IoT crop detection', 'top_k': 3, 'mode': 'hybrid', 'models': ['gemini-1.5-flash'], 'compare': False}, timeout=15)
data = r.json()
print(f'/v2/enhance/multi: {r.status_code}, status: {data.get("status")}')

print()
print('=== Direct API ===')
r = requests.get(api + '/health', timeout=5)
print(f'API /health: {r.status_code}')