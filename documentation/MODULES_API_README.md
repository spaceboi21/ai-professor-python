# Modules API Documentation

This document describes the new Modules API endpoints for the AI Professor platform, which allow you to fetch all learning modules from the Pinecone database.

## Overview

The Modules API provides read-only access to all learning modules stored in the Pinecone vector database. It's designed to help you display a list of available modules to users and retrieve detailed information about specific modules.

## Base URL

```
http://localhost:8000/api/v1/modules
```

## Endpoints

### 1. Get All Modules

**Endpoint:** `GET /api/v1/modules/`

**Description:** Fetches all available learning modules from the Pinecone database.

**Response:**
```json
{
  "success": true,
  "total_modules": 17,
  "modules": [
    {
      "module_id": "hep_001",
      "module_title": "Introduction to Psychology",
      "author": "Anaïs Mallea",
      "teaching_unit": "UE Psychologie",
      "semester": "Semester 1",
      "difficulty_level": "Beginner",
      "estimated_duration": 120,
      "pedagogical_tags": ["psychology", "introduction", "basics"],
      "keywords": ["psychology", "development", "learning"],
      "theoretical_concepts": ["cognitive development", "learning theory"],
      "bibliography": ["Reference 1", "Reference 2"],
      "prerequisites": [],
      "description": "Introduction to basic psychological concepts...",
      "upload_date": "2024-01-15",
      "namespace": "hep_001",
      "total_chunks": 15,
      "vector_count": 150
    }
  ],
  "index_name": "hep-learning-modules",
  "total_vectors": 2550
}
```

### 2. Get Module by ID

**Endpoint:** `GET /api/v1/modules/{module_id}`

**Description:** Fetches detailed information about a specific module by its ID.

**Parameters:**
- `module_id` (path): The unique identifier of the module

**Response:**
```json
{
  "success": true,
  "module": {
    "module_id": "hep_001",
    "module_title": "Introduction to Psychology",
    "author": "Anaïs Mallea",
    "teaching_unit": "UE Psychologie",
    "semester": "Semester 1",
    "difficulty_level": "Beginner",
    "estimated_duration": 120,
    "pedagogical_tags": ["psychology", "introduction", "basics"],
    "keywords": ["psychology", "development", "learning"],
    "theoretical_concepts": ["cognitive development", "learning theory"],
    "bibliography": ["Reference 1", "Reference 2"],
    "prerequisites": [],
    "description": "Introduction to basic psychological concepts...",
    "upload_date": "2024-01-15",
    "namespace": "hep_001",
    "total_chunks": 15,
    "vector_count": 150
  },
  "content_preview": "This module introduces students to fundamental concepts in psychology..."
}
```

### 3. Get Modules Summary

**Endpoint:** `GET /api/v1/modules/stats/summary`

**Description:** Provides a summary of all modules with basic statistics.

**Response:**
```json
{
  "success": true,
  "index_name": "hep-learning-modules",
  "total_modules": 17,
  "total_vectors": 2550,
  "namespaces_count": 17,
  "index_stats": {
    "total_vector_count": 2550,
    "dimension": 384,
    "index_fullness": 0.85
  }
}
```

## Usage Examples

### Frontend Integration

```javascript
// Fetch all modules
async function fetchAllModules() {
  try {
    const response = await fetch('/api/v1/modules/');
    const data = await response.json();
    
    if (data.success) {
      console.log(`Found ${data.total_modules} modules`);
      return data.modules;
    }
  } catch (error) {
    console.error('Failed to fetch modules:', error);
  }
}

// Fetch specific module
async function fetchModule(moduleId) {
  try {
    const response = await fetch(`/api/v1/modules/${moduleId}`);
    const data = await response.json();
    
    if (data.success) {
      return data.module;
    }
  } catch (error) {
    console.error('Failed to fetch module:', error);
  }
}

// Get modules summary
async function getModulesSummary() {
  try {
    const response = await fetch('/api/v1/modules/stats/summary');
    const data = await response.json();
    
    if (data.success) {
      console.log(`Total modules: ${data.total_modules}`);
      console.log(`Total vectors: ${data.total_vectors}`);
    }
  } catch (error) {
    console.error('Failed to get summary:', error);
  }
}
```

### Python Integration

```python
import aiohttp
import asyncio

async def fetch_modules():
    async with aiohttp.ClientSession() as session:
        # Get all modules
        async with session.get('http://localhost:8000/api/v1/modules/') as response:
            if response.status == 200:
                data = await response.json()
                modules = data.get('modules', [])
                print(f"Found {len(modules)} modules")
                
                for module in modules:
                    print(f"- {module['module_title']} by {module['author']}")
        
        # Get summary
        async with session.get('http://localhost:8000/api/v1/modules/stats/summary') as response:
            if response.status == 200:
                data = await response.json()
                print(f"Total vectors: {data['total_vectors']}")

# Run the async function
asyncio.run(fetch_modules())
```

## Error Handling

The API returns appropriate HTTP status codes and error messages:

- `200 OK`: Request successful
- `404 Not Found`: Module or index not found
- `500 Internal Server Error`: Server-side error

Error responses include a `detail` field with more information:

```json
{
  "detail": "Module hep_999 not found"
}
```

## Testing

You can test the API endpoints using the provided test script:

```bash
# Make sure your API server is running
python server.py

# In another terminal, run the test script
python test_modules_api.py
```

## Dependencies

The Modules API requires:
- FastAPI
- Pinecone vector database connection
- Proper configuration of Pinecone credentials

## Notes

- The API is read-only and designed for displaying module information to users
- Module metadata is extracted from the Pinecone vector database
- The API automatically handles different document structures and metadata formats
- All endpoints are asynchronous for better performance
- The API includes comprehensive error handling and logging
