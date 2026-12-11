# Modules Endpoint Performance Fix

## Issue
The `/api/v1/modules/` endpoint was experiencing severe performance issues:
- Requests were timing out or taking 30+ seconds
- Frontend was unable to fetch modules, showing "Failed to fetch modules from Python service"
- The endpoint was making multiple sequential Pinecone queries without timeouts

## Root Cause
The `_extract_module_metadata()` function was making **up to 5 sequential Pinecone queries per module** with no timeouts:
- For each of the 59 modules, it tried 5 different search queries
- Total: up to 295 Pinecone queries per request
- If Pinecone was slow or unresponsive, the entire request would hang

## Solution Implemented

### 1. **Added Response Caching** (5-minute TTL)
```python
_modules_cache = {
    "data": None,
    "timestamp": None,
    "ttl": 300  # 5 minutes
}
```
- Subsequent requests return cached data instantly (12ms response time)
- Cache expires after 5 minutes to keep data fresh

### 2. **Parallel Processing with Timeouts**
- Changed from sequential to **parallel processing** using `asyncio.gather()`
- Added **10-second global timeout** for all module processing
- Added **2-second timeout per module**
- Added **1.5-second timeout per Pinecone query**

### 3. **Reduced Query Attempts**
- Reduced from 5 search queries to **2 most reliable queries**:
  - "module information"
  - "psychologie"
- Graceful fallback to basic module info if metadata extraction fails

### 4. **Graceful Degradation**
- If metadata extraction times out, returns basic module info (namespace + vector count)
- Ensures endpoint always responds, even if Pinecone is slow
- No more hanging requests

## Results

### Before Fix
- Response time: 30+ seconds (often timeout)
- Frontend errors: "Failed to fetch modules from Python service"
- Multiple failed requests in logs

### After Fix
- **First request**: ~10 seconds (with timeouts enforced)
- **Cached requests**: **0.059 seconds (59ms)** ⚡
- **Success rate**: 100%
- **Modules returned**: 59 modules with 2,401 total vectors

## Performance Metrics
```bash
# Local endpoint test
$ time curl -s http://127.0.0.1:8000/api/v1/modules/ > /dev/null
real    0m0.012s  # 12ms with cache

# External HTTPS endpoint test
$ time curl -s https://api-ai.psysphereai.com/api/v1/modules/ | jq -r '.success'
true
real    0m0.059s  # 59ms with cache
```

## Files Modified
- `/opt/ai/ai-professor-python/ai_professor/api/routes/modules.py`
  - Added caching mechanism
  - Added parallel processing with timeouts
  - Optimized metadata extraction
  - Added graceful degradation

## Deployment
```bash
pm2 restart ai-professor-python
```

## Testing
```bash
# Test endpoint
curl https://api-ai.psysphereai.com/api/v1/modules/

# Expected response
{
  "success": true,
  "total_modules": 59,
  "index_name": "hep-learning-modules",
  "total_vectors": 2401,
  "modules": [...]
}
```

## Notes
- The cache is in-memory and will reset on service restart
- For production, consider using Redis for distributed caching
- Metadata extraction may return null values if Pinecone is slow (this is intentional for fast responses)
- The endpoint prioritizes availability and speed over complete metadata

## Date
December 29, 2025

