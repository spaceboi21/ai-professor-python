# 🔗 NestJS Backend Integration Guide for Internship Case Ingestion

## 📋 For NestJS Backend Team

This document provides the integration steps and code examples for connecting your NestJS backend with the new Python AI case ingestion system.

---

## 🎯 What Changed

The Python AI backend now has **2 new endpoints** for case management:

1. `POST /api/v1/internship/cases/ingest` - Upload case to Pinecone
2. `POST /api/v1/internship/cases/delete` - Delete case from Pinecone

These endpoints must be called whenever a school admin creates, updates, or deletes a case.

---

## 🔌 Integration Points

### **1. When Admin Creates a Case**

**File**: `src/modules/internship/internship-case.service.ts`

**Method**: `create()` or `createCase()`

**What to Add**:

```typescript
async create(createDto: CreateCaseDto, userId: string) {
  // 1. Your existing MongoDB save logic
  const case = await this.caseModel.create({
    ...createDto,
    created_by: userId,
    // ... other fields
  });

  // 2. NEW: Ingest case into Python AI backend (Pinecone)
  try {
    await this.pythonInternshipService.ingestCase({
      case_id: case._id.toString(),
      case_title: case.title,
      case_content: case.case_content || case.description,
      case_documents: case.case_documents?.map(doc => ({
        url: doc.url,
        type: doc.type || 'application/pdf',
        name: doc.name
      })) || [],
      metadata: {
        difficulty_level: case.patient_simulation_config?.difficulty_level,
        dsm5_diagnosis: case.patient_simulation_config?.patient_profile?.condition,
        created_by: userId,
        internship_id: case.internship_id?.toString()
      }
    });

    this.logger.log(`Case ingested into Python AI: ${case._id}`);
  } catch (error) {
    this.logger.error(`Failed to ingest case into Python AI: ${error.message}`);
    // Don't fail the entire operation, just log the error
    // You might want to queue for retry or notify admin
  }

  return case;
}
```

---

### **2. When Admin Updates a Case**

**File**: `src/modules/internship/internship-case.service.ts`

**Method**: `update()` or `updateCase()`

**What to Add**:

```typescript
async update(caseId: string, updateDto: UpdateCaseDto, userId: string) {
  // 1. Your existing MongoDB update logic
  const updatedCase = await this.caseModel.findByIdAndUpdate(
    caseId,
    { ...updateDto, updated_at: new Date() },
    { new: true }
  );

  // 2. NEW: Re-ingest case into Python AI (replaces old version)
  if (updateDto.case_content || updateDto.case_documents) {
    try {
      await this.pythonInternshipService.ingestCase({
        case_id: updatedCase._id.toString(),
        case_title: updatedCase.title,
        case_content: updatedCase.case_content || updatedCase.description,
        case_documents: updatedCase.case_documents?.map(doc => ({
          url: doc.url,
          type: doc.type || 'application/pdf',
          name: doc.name
        })) || [],
        metadata: {
          difficulty_level: updatedCase.patient_simulation_config?.difficulty_level,
          dsm5_diagnosis: updatedCase.patient_simulation_config?.patient_profile?.condition,
          updated_by: userId,
          updated_at: new Date().toISOString()
        }
      });

      this.logger.log(`Case re-ingested into Python AI: ${caseId}`);
    } catch (error) {
      this.logger.error(`Failed to re-ingest case: ${error.message}`);
    }
  }

  return updatedCase;
}
```

---

### **3. When Admin Deletes a Case**

**File**: `src/modules/internship/internship-case.service.ts`

**Method**: `delete()` or `deleteCase()`

**What to Add**:

```typescript
async delete(caseId: string, userId: string) {
  // 1. Your existing MongoDB soft delete logic
  const deletedCase = await this.caseModel.findByIdAndUpdate(
    caseId,
    { 
      deleted_at: new Date(),
      deleted_by: userId 
    },
    { new: true }
  );

  // 2. NEW: Delete case from Python AI (Pinecone)
  try {
    await this.pythonInternshipService.deleteCase({
      case_id: caseId
    });

    this.logger.log(`Case deleted from Python AI: ${caseId}`);
  } catch (error) {
    this.logger.error(`Failed to delete case from Python AI: ${error.message}`);
  }

  return { success: true, message: 'Case deleted successfully' };
}
```

---

### **4. Add Methods to PythonInternshipService**

**File**: `src/modules/internship/python-internship.service.ts`

**Add these methods**:

```typescript
import { Injectable, Logger } from '@nestjs/common';
import { HttpService } from '@nestjs/axios';
import { ConfigService } from '@nestjs/config';
import { firstValueFrom } from 'rxjs';

@Injectable()
export class PythonInternshipService {
  private readonly logger = new Logger(PythonInternshipService.name);
  private readonly pythonApiUrl: string;

  constructor(
    private readonly httpService: HttpService,
    private readonly configService: ConfigService,
  ) {
    this.pythonApiUrl = this.configService.get<string>('PYTHON_API_URL') || 'http://localhost:8000';
  }

  /**
   * Ingest case into Python AI backend (Pinecone).
   * Called when admin creates or updates a case.
   */
  async ingestCase(request: {
    case_id: string;
    case_title: string;
    case_content: string;
    case_documents?: Array<{
      url: string;
      type: string;
      name: string;
    }>;
    metadata?: Record<string, any>;
  }): Promise<{
    success: boolean;
    case_id: string;
    chunks_created?: number;
    documents_processed?: number;
    vectors_uploaded?: number;
    message: string;
    error?: string;
  }> {
    try {
      this.logger.log(`Ingesting case into Python AI: ${request.case_id}`);

      const response = await firstValueFrom(
        this.httpService.post(
          `${this.pythonApiUrl}/api/v1/internship/cases/ingest`,
          request,
          {
            headers: { 'Content-Type': 'application/json' },
            timeout: 30000, // 30 second timeout
          }
        )
      );

      this.logger.log(`Case ingestion successful: ${request.case_id}, chunks: ${response.data.chunks_created}`);
      return response.data;
    } catch (error) {
      this.logger.error(`Case ingestion failed: ${error.message}`, error.stack);
      throw new Error(`Failed to ingest case: ${error.message}`);
    }
  }

  /**
   * Delete case from Python AI backend (Pinecone).
   * Called when admin deletes a case.
   */
  async deleteCase(request: {
    case_id: string;
  }): Promise<{
    success: boolean;
    case_id: string;
    message: string;
    error?: string;
  }> {
    try {
      this.logger.log(`Deleting case from Python AI: ${request.case_id}`);

      const response = await firstValueFrom(
        this.httpService.post(
          `${this.pythonApiUrl}/api/v1/internship/cases/delete`,
          request,
          {
            headers: { 'Content-Type': 'application/json' },
            timeout: 10000, // 10 second timeout
          }
        )
      );

      this.logger.log(`Case deletion successful: ${request.case_id}`);
      return response.data;
    } catch (error) {
      this.logger.error(`Case deletion failed: ${error.message}`, error.stack);
      throw new Error(`Failed to delete case: ${error.message}`);
    }
  }

  // ... your existing methods (initializePatient, sendPatientMessage, etc.)
}
```

---

## 📝 **Case Content Format**

When saving `case_content` in MongoDB, recommend this format to admins:

```
CHIEF COMPLAINT:
[Patient's primary concern]

HISTORY OF PRESENT ILLNESS:
[Detailed symptom history]

PAST PSYCHIATRIC HISTORY:
[Previous diagnoses, treatments]

SOCIAL HISTORY:
[Occupation, relationships, substance use]

MENTAL STATUS EXAM:
Appearance: [Physical presentation]
Behavior: [Observable behaviors]
Speech: [Rate, rhythm]
Mood: [Patient's stated mood]
Affect: [Your observed affect]
Thought Process: [Logical, organized, etc.]
Thought Content: [Delusions, SI/HI, etc.]

SYMPTOMS:
- [List all symptoms with duration, frequency]

DIAGNOSIS:
[DSM-5 diagnosis with code]
```

**Why?** The Python AI parser recognizes these section headers and extracts them into structured chunks for optimal AI responses.

---

## 🎯 **Where Case Content Comes From**

In your case schema, the content should come from:

```typescript
// Option 1: Dedicated case_content field
case_content: string;  // Full clinical case description

// Option 2: Combine multiple fields
const case_content = `
CHIEF COMPLAINT:
${case.patient_simulation_config.patient_profile.chief_complaint || 'Not specified'}

HISTORY OF PRESENT ILLNESS:
${case.patient_simulation_config.patient_profile.history || ''}

SYMPTOMS:
${case.patient_simulation_config.patient_profile.symptoms?.join('\n- ') || ''}

... (build from existing fields)
`;

// Option 3: Let admin paste full case
// Add a textarea field in admin UI where they paste the full clinical case
```

**Recommendation**: Add a dedicated `case_content` rich text field in the admin interface where professors can paste or type the full clinical case.

---

## 🔄 **Background Processing (Optional)**

For better UX, consider processing ingestion in the background:

```typescript
import { InjectQueue } from '@nestjs/bull';
import { Queue } from 'bull';

@Injectable()
export class InternshipCaseService {
  constructor(
    @InjectQueue('case-ingestion') private caseIngestionQueue: Queue,
  ) {}

  async create(createDto: CreateCaseDto) {
    // 1. Save to MongoDB immediately
    const case = await this.caseModel.create(createDto);

    // 2. Queue Python ingestion (non-blocking)
    await this.caseIngestionQueue.add('ingest-case', {
      case_id: case._id.toString(),
      case_title: case.title,
      case_content: case.case_content,
      case_documents: case.case_documents,
    });

    return case;
  }
}

// processor.ts
@Processor('case-ingestion')
export class CaseIngestionProcessor {
  @Process('ingest-case')
  async handleIngestion(job: Job) {
    try {
      await this.pythonService.ingestCase(job.data);
    } catch (error) {
      // Retry or log error
      throw error;
    }
  }
}
```

---

## 🧪 **Testing**

### **1. Test Case Creation**

```bash
# Via your NestJS API
curl -X POST http://localhost:3000/api/internship/cases \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Case - Anxiety",
    "case_content": "CHIEF COMPLAINT:\nPersistent worry...",
    "internship_id": "...",
    "patient_simulation_config": {...}
  }'
```

**Check:**
1. Case saved in MongoDB ✅
2. Python API logs show: "Case ingestion requested" ✅
3. Response includes `chunks_created` ✅

### **2. Verify in Patient Simulation**

```bash
# Initialize patient
curl -X POST http://localhost:3000/api/internship/patient/initialize \
  -d '{"case_id": "YOUR_CASE_ID", ...}'
```

**Check Python logs for:**
```
Case context retrieved for initialization | case_id=... | has_case_context=True
```

---

## ⚠️ **Error Handling**

### **When Python API is Down**

```typescript
try {
  await this.pythonInternshipService.ingestCase(...);
} catch (error) {
  // Don't fail the case creation
  this.logger.error('Python AI ingestion failed', error);
  
  // Option 1: Queue for retry
  await this.retryQueue.add('retry-ingestion', { case_id, ... });
  
  // Option 2: Store in "pending_ingestion" table
  await this.pendingIngestionModel.create({ case_id, ... });
  
  // Option 3: Just log and notify admin
  await this.notificationService.notifyAdmin(
    'Case created but AI ingestion failed. Case will work with basic info only.'
  );
}
```

### **Retry Logic**

```typescript
async ingestCase(request, retries = 3) {
  for (let i = 0; i < retries; i++) {
    try {
      return await this.pythonService.ingestCase(request);
    } catch (error) {
      if (i === retries - 1) throw error;
      await this.delay(1000 * (i + 1)); // Exponential backoff
    }
  }
}
```

---

## 📊 **Monitoring**

### **Add Health Check**

```typescript
@Get('health/python-ai')
async checkPythonAI() {
  try {
    const response = await firstValueFrom(
      this.httpService.get(`${this.pythonApiUrl}/api/v1/internship/health`)
    );
    return { status: 'healthy', python_ai: response.data };
  } catch (error) {
    return { status: 'unhealthy', error: error.message };
  }
}
```

### **Track Metrics**

```typescript
// After each ingestion
await this.metricsService.increment('internship.cases.ingested');
await this.metricsService.timing('internship.ingestion.duration', duration);
```

---

## 🎓 **Admin UI Recommendations**

### **Case Form Fields**

```typescript
// Add to your case form
{
  title: string;
  description: string;
  
  // NEW: Full clinical case content
  case_content: string; // Rich text editor
  
  // Existing fields
  patient_simulation_config: {...};
  case_documents: [...];
}
```

### **UI Feedback**

```typescript
// Show ingestion status
<div class="case-ingestion-status">
  {case.pinecone_ingested ? (
    <Badge color="green">✓ AI-Ready</Badge>
  ) : (
    <Badge color="yellow">⏳ Processing...</Badge>
  )}
</div>
```

---

## 🚀 **Deployment Checklist**

- [ ] Add `PYTHON_API_URL` to environment variables
- [ ] Update `PythonInternshipService` with new methods
- [ ] Integrate ingestion in case `create()` method
- [ ] Integrate ingestion in case `update()` method
- [ ] Integrate deletion in case `delete()` method
- [ ] Add error handling and logging
- [ ] Test with sample case
- [ ] Verify patient simulation uses case context
- [ ] Monitor Python AI health endpoint
- [ ] Document for admin users

---

## 📞 **Support**

**Python AI Endpoints:**
- Health: `GET /api/v1/internship/health`
- Ingest: `POST /api/v1/internship/cases/ingest`
- Delete: `POST /api/v1/internship/cases/delete`

**Documentation:**
- Full Guide: `/opt/ai/ai-professor-python/CASE_INGESTION_GUIDE.md`
- API Docs: `http://localhost:8000/docs`

---

## ✨ **Summary**

**3 Simple Steps:**

1. **On Case Create/Update**: Call `pythonService.ingestCase()`
2. **On Case Delete**: Call `pythonService.deleteCase()`
3. **Handle Errors**: Log and optionally retry

That's it! The AI simulators will automatically use the case content to provide realistic, context-aware responses.

---

**Ready to integrate?** Start with step 1 (case creation) and test with a simple case. The Python AI backend handles all the complexity of parsing, chunking, and storing.

