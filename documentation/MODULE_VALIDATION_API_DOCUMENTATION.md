# Module Validation API Documentation

## Overview

The Module Validation API allows school admins to check if a module they want to create is covered in the Pinecone knowledge base. This prevents creation of modules that the AI system cannot properly support.

## API Endpoint

### POST `/api/v1/chat/module/validate`

**Purpose**: Validate if a module exists in the knowledge base before creation.

**Use Case**: School admins call this API from the NestJS backend when creating new modules to ensure the AI system can support the module content.

## Request Format

### Request Body

```json
{
  "module_title": "Diabetes Management",
  "module_subject": "Endocrinology",
  "module_description": "Managing blood sugar control and lifestyle modifications for Type 2 diabetes",
  "module_category": "clinical"
}
```

### Request Parameters

| Parameter | Type | Required | Description |
|-----------|------|----------|-------------|
| `module_title` | string | ✅ | Title of the module |
| `module_subject` | string | ❌ | Subject area of the module |
| `module_description` | string | ✅ | Detailed description of the module |
| `module_category` | string | ❌ | Category (clinical, humanities, etc.) |

## Response Format

### Success Response

```json
{
  "module_exists": true,
  "confidence_score": 0.85,
  "index_used": "clinical-scientific-corpus",
  "message": "Module 'Diabetes Management' is covered in our knowledge base. You can proceed with creating this module.",
  "module_title": "Diabetes Management",
  "module_description": "Managing blood sugar control and lifestyle modifications for Type 2 diabetes",
  "validation_details": {
    "total_documents_found": 5,
    "max_similarity_score": 0.85,
    "min_similarity_threshold": 0.7,
    "search_query": "Diabetes Management Endocrinology Managing blood sugar control and lifestyle modifications for Type 2 diabetes",
    "relevant_document_titles": [
      "Diabetes Management Guidelines",
      "Type 2 Diabetes Treatment Protocols",
      "Endocrinology Best Practices"
    ],
    "index_used": "clinical-scientific-corpus"
  }
}
```

### Failure Response (Module Not Found)

```json
{
  "module_exists": false,
  "confidence_score": 0.25,
  "index_used": "clinical-scientific-corpus",
  "message": "Module 'Advanced Quantum Physics in Medicine' is not sufficiently covered in our knowledge base. Please contact the system administrator or choose a different module topic.",
  "module_title": "Advanced Quantum Physics in Medicine",
  "module_description": "Application of quantum mechanics in medical diagnostics",
  "validation_details": {
    "total_documents_found": 0,
    "max_similarity_score": 0.25,
    "min_similarity_threshold": 0.7,
    "search_query": "Advanced Quantum Physics in Medicine Physics Application of quantum mechanics in medical diagnostics",
    "relevant_document_titles": [],
    "index_used": "clinical-scientific-corpus"
  }
}
```

## Response Parameters

| Parameter | Type | Description |
|-----------|------|-------------|
| `module_exists` | boolean | Whether the module is covered in the knowledge base |
| `confidence_score` | float | Similarity score (0.0 to 1.0) |
| `index_used` | string | Which Pinecone index was searched |
| `message` | string | Human-readable message for the admin |
| `module_title` | string | Original module title |
| `module_description` | string | Original module description |
| `validation_details` | object | Detailed validation information |

### Validation Details

| Parameter | Type | Description |
|-----------|------|-------------|
| `total_documents_found` | integer | Number of relevant documents found |
| `max_similarity_score` | float | Highest similarity score found |
| `min_similarity_threshold` | float | Minimum threshold for validation |
| `search_query` | string | The query used for validation |
| `relevant_document_titles` | array | Titles of relevant documents found |
| `index_used` | string | Which index was used for search |

## Index Selection Logic

The API automatically selects the appropriate Pinecone index based on module content:

### Clinical Index (`clinical-scientific-corpus`)
- **Used for**: Medical, clinical, scientific modules
- **Keywords**: diagnosis, treatment, procedures, medical specialties
- **Examples**: Cardiology, Endocrinology, Internal Medicine

### Literary Index (`literary-philosophical-corpus`)
- **Used for**: Humanities, ethics, cultural modules
- **Keywords**: ethics, humanities, narrative, cultural, communication
- **Examples**: Medical Ethics, Medical Humanities, Cultural Medicine

## Usage Examples

### Example 1: Clinical Module (Should Exist)

**Request**:
```bash
POST /api/v1/chat/module/validate
```

```json
{
  "module_title": "Cardiology Assessment",
  "module_subject": "Cardiology",
  "module_description": "Comprehensive cardiac evaluation and diagnostic procedures",
  "module_category": "clinical"
}
```

**Expected Response**:
```json
{
  "module_exists": true,
  "confidence_score": 0.82,
  "index_used": "clinical-scientific-corpus",
  "message": "Module 'Cardiology Assessment' is covered in our knowledge base. You can proceed with creating this module."
}
```

### Example 2: Humanities Module (Should Exist)

**Request**:
```json
{
  "module_title": "Medical Ethics",
  "module_subject": "Medical Humanities",
  "module_description": "Ethical considerations in medical practice and patient care",
  "module_category": "humanities"
}
```

**Expected Response**:
```json
{
  "module_exists": true,
  "confidence_score": 0.78,
  "index_used": "literary-philosophical-corpus",
  "message": "Module 'Medical Ethics' is covered in our knowledge base. You can proceed with creating this module."
}
```

### Example 3: Non-existent Module (Should Not Exist)

**Request**:
```json
{
  "module_title": "Advanced Quantum Physics in Medicine",
  "module_subject": "Physics",
  "module_description": "Application of quantum mechanics in medical diagnostics",
  "module_category": "experimental"
}
```

**Expected Response**:
```json
{
  "module_exists": false,
  "confidence_score": 0.25,
  "index_used": "clinical-scientific-corpus",
  "message": "Module 'Advanced Quantum Physics in Medicine' is not sufficiently covered in our knowledge base. Please contact the system administrator or choose a different module topic."
}
```

## NestJS Integration

### Service Implementation

```typescript
// module-validation.service.ts
import { Injectable } from '@nestjs/common';
import { HttpService } from '@nestjs/axios';
import { firstValueFrom } from 'rxjs';

export interface ModuleValidationRequest {
  module_title: string;
  module_subject?: string;
  module_description: string;
  module_category?: string;
}

export interface ModuleValidationResponse {
  module_exists: boolean;
  confidence_score: number;
  index_used: string;
  message: string;
  module_title: string;
  module_description: string;
  validation_details: {
    total_documents_found: number;
    max_similarity_score: number;
    min_similarity_threshold: number;
    search_query: string;
    relevant_document_titles: string[];
    index_used: string;
  };
}

@Injectable()
export class ModuleValidationService {
  constructor(private httpService: HttpService) {}

  async validateModule(request: ModuleValidationRequest): Promise<ModuleValidationResponse> {
    try {
      const response = await firstValueFrom(
        this.httpService.post<ModuleValidationResponse>(
          'http://localhost:8000/api/v1/chat/module/validate',
          request
        )
      );
      
      return response.data;
    } catch (error) {
      throw new Error(`Module validation failed: ${error.message}`);
    }
  }
}
```

### Controller Implementation

```typescript
// modules.controller.ts
import { Controller, Post, Body, BadRequestException } from '@nestjs/common';
import { ModuleValidationService } from './module-validation.service';

export class CreateModuleDto {
  title: string;
  subject?: string;
  description: string;
  category?: string;
}

@Controller('modules')
export class ModulesController {
  constructor(
    private moduleValidationService: ModuleValidationService,
    private moduleService: ModuleService
  ) {}

  @Post()
  async createModule(@Body() moduleData: CreateModuleDto) {
    // Validate module exists in knowledge base
    const validation = await this.moduleValidationService.validateModule({
      module_title: moduleData.title,
      module_subject: moduleData.subject,
      module_description: moduleData.description,
      module_category: moduleData.category
    });

    if (!validation.module_exists) {
      throw new BadRequestException({
        message: validation.message,
        details: validation.validation_details,
        error: 'MODULE_NOT_COVERED'
      });
    }

    // Proceed with module creation
    const module = await this.moduleService.create(moduleData);
    
    return {
      success: true,
      module,
      validation: {
        exists: validation.module_exists,
        confidence: validation.confidence_score,
        index_used: validation.index_used
      }
    };
  }
}
```

### Frontend Integration

```typescript
// module-creation.component.ts
export class ModuleCreationComponent {
  async createModule(moduleData: CreateModuleDto) {
    try {
      const response = await this.moduleService.create(moduleData);
      
      // Show success message
      this.showSuccess('Module created successfully!');
      
    } catch (error) {
      if (error.error?.error === 'MODULE_NOT_COVERED') {
        // Show specific error for uncovered modules
        this.showError(
          'This module is not covered in our knowledge base. ' +
          'Please contact the system administrator or choose a different topic.'
        );
      } else {
        // Show generic error
        this.showError('Failed to create module. Please try again.');
      }
    }
  }
}
```

## Error Handling

### Common Error Responses

#### 1. Knowledge Base Unavailable
```json
{
  "module_exists": false,
  "confidence_score": 0.0,
  "index_used": "none",
  "message": "Knowledge base validation not available. Please contact system administrator.",
  "validation_details": {
    "error": "Knowledge validator not available",
    "available_indexes": []
  }
}
```

#### 2. Validation Failure
```json
{
  "module_exists": false,
  "confidence_score": 0.0,
  "index_used": "error",
  "message": "Module validation failed. Please contact system administrator.",
  "validation_details": {
    "error": "Connection timeout",
    "error_type": "validation_failure"
  }
}
```

## Configuration

### Environment Variables

The module validation uses the same configuration as the multi-index system:

```bash
# Enable multi-index functionality
ENABLE_MULTI_INDEX=true

# Index names
CLINICAL_INDEX_NAME=clinical-scientific-corpus
LITERARY_INDEX_NAME=literary-philosophical-corpus

# Validation thresholds
KNOWLEDGE_BASE_MIN_SIMILARITY=0.7
KNOWLEDGE_BASE_MIN_DOCS=1
```

### Threshold Configuration

- **Minimum Similarity**: 0.7 (70% similarity required)
- **Minimum Documents**: 1 (at least one relevant document)
- **Search Depth**: 10 documents (top_k parameter)

## Testing

### Run Test Script

```bash
python test_module_validation.py
```

### Test Different Module Types

```python
# Test clinical modules
clinical_modules = [
    "Diabetes Management",
    "Cardiology Assessment", 
    "Hypertension Treatment"
]

# Test humanities modules
humanities_modules = [
    "Medical Ethics",
    "Narrative Medicine",
    "Cultural Competence"
]

# Test non-existent modules
non_existent_modules = [
    "Advanced Quantum Physics in Medicine",
    "Extraterrestrial Medicine"
]
```

## Best Practices

### 1. Provide Detailed Descriptions
- Include comprehensive module descriptions
- Specify subject areas clearly
- Use relevant keywords

### 2. Use Appropriate Categories
- `clinical` for medical/scientific modules
- `humanities` for ethics/cultural modules
- `general` for mixed-content modules

### 3. Handle Validation Results
- Check `module_exists` boolean
- Use `confidence_score` for quality assessment
- Display appropriate messages to users

### 4. Monitor Validation Logs
```bash
# Check validation logs
grep "Module validation" logs/app.log
```

## Security Considerations

1. **Input Validation**: Validate all input parameters
2. **Rate Limiting**: Implement rate limiting for validation requests
3. **Authentication**: Ensure only authorized users can validate modules
4. **Logging**: Log all validation attempts for audit purposes

## Performance Considerations

1. **Caching**: Consider caching validation results for similar modules
2. **Async Processing**: Handle validation asynchronously for better UX
3. **Timeout Handling**: Implement proper timeout handling for Pinecone queries
4. **Fallback Strategy**: Provide fallback behavior if validation fails

This API ensures that school admins only create modules that the AI system can properly support, maintaining quality and preventing issues with unsupported content. 