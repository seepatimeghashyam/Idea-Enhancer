import requests
r = requests.get('http://127.0.0.1:5500/get-started.js', timeout=10)
print('get-started.js:', r.status_code, len(r.text), 'bytes')
# Print first 500 chars, replacing non-ascii
print(r.text[:500].encode('ascii', 'replace').decode('ascii'))