import requests

# Test JS modules
for js in ['get-started.js', 'search.js', 'results.js', 'history.js', 'settings.js', 'shared/auth.js', 'shared/router.js']:
    r = requests.get(f'http://127.0.0.1:5500/{js}', timeout=10)
    print(f'{js}: {r.status_code} ({len(r.text)} bytes)')

# Check if auth.js has export
r = requests.get('http://127.0.0.1:5500/shared/auth.js', timeout=10)
if 'export const Auth' in r.text:
    print('auth.js: HAS export const Auth')
else:
    print('auth.js: MISSING export const Auth')

# Check if router.js has export
r = requests.get('http://127.0.0.1:5500/shared/router.js', timeout=10)
if 'export const Router' in r.text:
    print('router.js: HAS export const Router')
else:
    print('router.js: MISSING export const Router')

if 'export function createNavLink' in r.text:
    print('router.js: HAS export function createNavLink')
else:
    print('router.js: MISSING export function createNavLink')