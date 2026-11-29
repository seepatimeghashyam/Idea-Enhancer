import requests

base_url = 'http://localhost:5500'

print('Testing get-started.html...')
r = requests.get(base_url + '/get-started.html', timeout=5)
print('Status:', r.status_code, 'Length:', len(r.text))

# Check if auth-container exists
if 'auth-container' in r.text:
    print('auth-container FOUND')
else:
    print('auth-container NOT found')

# Check if the module script is included
if 'type="module"' in r.text and 'get-started.js' in r.text:
    print('Module script tag FOUND')
else:
    print('Module script tag NOT found')

# Check if shared/auth.js is included
if 'shared/auth.js' in r.text:
    print('shared/auth.js script tag FOUND')
else:
    print('shared/auth.js script tag NOT found')