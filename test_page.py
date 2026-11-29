import requests
r = requests.get('http://127.0.0.1:5500/get-started.html', timeout=10)
print('get-started.html loaded:', r.status_code)

if 'type="module"' in r.text and 'get-started.js' in r.text:
    print('Module script tag FOUND')
else:
    print('Module script tag NOT found')

if 'auth-container' in r.text:
    print('auth-container in HTML: YES')
else:
    print('auth-container in HTML: NO')