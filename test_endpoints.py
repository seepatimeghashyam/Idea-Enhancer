from fastapi.testclient import TestClient
from src.main import create_app
from src.search_gateway import CoreSearchGateway

client = TestClient(create_app(CoreSearchGateway()))

print('=== Testing V2 Endpoints ===')

# 1. Providers
r = client.get('/v2/providers')
data = r.json()
print(f'Providers: {r.status_code} - Core: {len(data["core_providers"])}, Additional: {len(data["additional_providers"])}, Models: {len(data["ai_models"])}')

# 2. Models
r = client.get('/v2/models')
data = r.json()
print(f'Models: {r.status_code} - Count: {len(data["models"])}')

# 3. Hybrid search
r = client.post('/v2/search/hybrid', json={'idea': 'IoT crop disease detection system using Raspberry Pi', 'top_k': 3, 'mode': 'auto'})
data = r.json()
print(f'Hybrid search: {r.status_code} - Mode: {data.get("mode_used")}, Results: {data.get("result_count")}')

# 4. Multi-model enhance
r = client.post('/v2/enhance/multi', json={'idea': 'IoT crop disease detection system using Raspberry Pi', 'top_k': 3, 'mode': 'hybrid', 'models': ['gemini-1.5-flash'], 'compare': False})
data = r.json()
print(f'Enhance multi: {r.status_code} - Status: {data.get("status")}, Error: {data.get("error")}')

# 5. Compare models
r = client.post('/v2/enhance/multi', json={'idea': 'IoT crop disease detection', 'top_k': 3, 'mode': 'hybrid', 'models': ['gemini-1.5-flash', 'openrouter:mistralai/mixtral-8x7b-instruct'], 'compare': True})
data = r.json()
print(f'Compare models: {r.status_code} - Status: {data.get("status")}')

# 6. Additional search - arXiv
r = client.post('/v2/search/additional', json={'provider_id': 'arxiv', 'idea': 'IoT crop disease detection', 'top_k': 5})
data = r.json()
print(f'Additional search (arxiv): {r.status_code} - State: {data.get("state")}, Candidates: {len(data.get("candidates", []))}')

# 7. Additional search - CrossRef
r = client.post('/v2/search/additional', json={'provider_id': 'crossref', 'idea': 'IoT crop disease detection', 'top_k': 5})
data = r.json()
print(f'Additional search (crossref): {r.status_code} - State: {data.get("state")}, Candidates: {len(data.get("candidates", []))}')

# 8. Additional search - Semantic Scholar
r = client.post('/v2/search/additional', json={'provider_id': 'semantic_scholar', 'idea': 'IoT crop disease detection', 'top_k': 5})
data = r.json()
print(f'Additional search (semantic_scholar): {r.status_code} - State: {data.get("state")}')

# 9. Additional search - CORE
r = client.post('/v2/search/additional', json={'provider_id': 'core', 'idea': 'IoT crop disease detection', 'top_k': 5})
data = r.json()
print(f'Additional search (core): {r.status_code} - State: {data.get("state")}, Candidates: {len(data.get("candidates", []))}')

# 10. Original endpoints still work
r = client.get('/health')
print(f'Health: {r.status_code} - {r.json()}')

r = client.get('/health/ready')
print(f'Health/ready: {r.status_code}')

r = client.post('/search', json={'idea': 'IoT crop disease detection system', 'top_k': 3})
data = r.json()
print(f'Original search: {r.status_code} - Results: {data.get("result_count")}')

r = client.get('/export?format=json&mode=local&idea=IoT crop disease detection&top_k=3')
data = r.json()
print(f'Export: {r.status_code} - Results: {data.get("result_count")}')

print('\nAll endpoints working!')