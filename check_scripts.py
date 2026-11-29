import requests
import re

base_url = 'http://localhost:5500'

# Check the HTML source
r = requests.get(base_url + '/get-started.html', timeout=5)
html = r.text

# Check if auth.js is included
if 'auth.js' in html:
    print('auth.js script tag FOUND')
else:
    print('auth.js script tag NOT FOUND')

# Check if shared/auth.js is included
if 'shared/auth.js' in html:
    print('shared/auth.js script tag FOUND')
else:
    print('shared/auth.js script tag NOT FOUND')

# Check the script tags at the bottom
scripts = re.findall(r'<script[^>]*src=["\']([^"\']+)["\'][^>]*>', html)
print('Script tags found:')
for s in scripts:
    print('  ', s)

# Check module scripts
module_scripts = re.findall(r'<script[^>]*type=["\']module["\'][^>]*src=["\']([^"\']+)["\'][^>]*>', html)
print('Module script tags:')
for s in module_scripts:
    print('  ', s)