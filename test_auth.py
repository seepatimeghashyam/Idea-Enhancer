import requests
r = requests.get('http://127.0.0.1:5500/shared/auth.js', timeout=10)
print('shared/auth.js:', r.status_code, len(r.text), 'bytes')
print(r.text[:500].encode('ascii', 'replace').decode('ascii'))