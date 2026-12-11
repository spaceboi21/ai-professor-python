# 🧠 Cross-Session Memory Integration Guide

## Overview

The Internship AI now has **persistent cross-session memory** that allows the virtual patient to remember everything from previous sessions. This solves critical issues where the patient would forget techniques learned in earlier sessions (like the safe place in EMDR therapy).

---

## 🎯 What This Solves

### ❌ Previous Behavior
- Patient: "I don't know what a safe place is" (even though it was installed in Session 1)
- Supervisor gives same feedback 5-6 times in a row
- No continuity between sessions in the same internship
- Each session starts from scratch

### ✅ New Behavior
- Patient remembers safe place, container technique, and all previously learned techniques
- Supervisor tracks student progress across all sessions
- Full context awareness of what happened in previous sessions
- Natural continuity in therapy progression

---

## 🏗️ Architecture

### New Service: `InternshipMemoryService`

Located: `/opt/ai/ai-professor-python/ai_professor/services/internship_memory_service.py`

**Stores:**
- Session summaries (what happened in each session)
- Patient memory (safe place, techniques learned, trauma targets, SUD levels)
- Student progress (skills demonstrated, strengths, areas for improvement)
- Supervisor feedback history

**Key by:** `internship_id` + `user_id`

---

## 📡 New API Endpoints

### 1. Save Session Summary
**POST** `/api/v1/internship/memory/session-summary`

```typescript
interface SaveSessionSummaryRequest {
  internship_id: string;
  user_id: string;
  session_summary: {
    session_number: number;
    session_type: string;  // e.g., "preparation", "desensitization", "patient_interview"
    duration_minutes: number;
    key_activities: string[];  // e.g., ["safe_place_installation", "trauma_target_identification"]
    outcomes: string;  // Brief summary of what was accomplished
    student_skills_demonstrated: string[];  // e.g., ["empathy", "active_listening"]
    feedback_highlights: string;  // Key supervisor feedback
  };
}
```

**When to call:** At the end of every session, before showing final feedback.

---

### 2. Update Patient Memory
**POST** `/api/v1/internship/memory/update-patient-memory`

```typescript
interface UpdatePatientMemoryRequest {
  internship_id: string;
  user_id: string;
  technique_learned?: string;  // e.g., "safe_place", "container", "resource_installation"
  safe_place_details?: string;  // e.g., "A quiet beach at sunset with warm sand"
  trauma_target?: {
    description: string;  // e.g., "Car accident - image of injured woman"
    sud: number;  // 0-10
    emotion: string;  // e.g., "fear", "guilt"
  };
  sud_level?: number;  // Current SUD level
  bls_preference?: string;  // e.g., "visual", "auditory", "tactile"
}
```

**When to call:** During a session when:
- Student installs safe place → Call with `technique_learned: "safe_place"` and `safe_place_details`
- Student identifies trauma target → Call with `trauma_target`
- Student completes BLS testing → Call with `bls_preference`
- SUD level changes significantly → Call with `sud_level`

---

### 3. Get Internship Memory
**GET** `/api/v1/internship/memory/{internship_id}/{user_id}`

```typescript
interface GetMemoryResponse {
  found: boolean;
  memory?: {
    internship_id: string;
    user_id: string;
    total_sessions: number;
    current_session_number: number;
    sessions: SessionSummary[];
    patient_memory: {
      techniques_learned: string[];
      safe_place_details: string | null;
      trauma_targets: TraumaTarget[];
      current_sud_baseline: number | null;
      bilateral_stimulation_preferences: string | null;
    };
    student_progress: {
      skills_demonstrated: Record<string, number>;  // skill -> count
      areas_of_strength: string[];
      areas_for_improvement: string[];
      supervisor_notes: Array<{
        note: string;
        session_number: number;
        timestamp: string;
      }>;
    };
  };
}
```

**When to call:** 
- At the start of a new session (to show student their progress)
- In the student dashboard (to display progress tracking)

---

## 🔌 NestJS Integration Steps

### Step 1: Update Session Start Flow

```typescript
// src/modules/internship/internship-session.service.ts

async startSession(internshipId: string, userId: string) {
  // 1. Check if this is the first session or a continuation
  const memory = await this.pythonInternshipService.getInternshipMemory(
    internshipId,
    userId
  );

  const sessionNumber = memory.found ? memory.memory.current_session_number + 1 : 1;
  
  // 2. Initialize patient session with memory context
  const patientSession = await this.pythonInternshipService.initializePatient({
    case_id: session.case_id,
    patient_profile: session.patient_profile,
    scenario_config: session.scenario_config,
    // NEW: Pass internship context
    internship_id: internshipId,
    user_id: userId,
  });

  // 3. Store session metadata
  await this.sessionModel.create({
    internship_id: internshipId,
    user_id: userId,
    session_number: sessionNumber,
    started_at: new Date(),
    // ... other fields
  });

  return {
    session_id: patientSession.session_id,
    session_number: sessionNumber,
    has_previous_sessions: memory.found,
    previous_techniques_learned: memory.found ? memory.memory.patient_memory.techniques_learned : [],
  };
}
```

---

### Step 2: Update Patient Message Flow

```typescript
// src/modules/internship/internship-session.service.ts

async sendPatientMessage(sessionId: string, studentMessage: string) {
  // Get session metadata
  const session = await this.sessionModel.findOne({ session_id: sessionId });

  // Send message to Python AI (already handles memory automatically)
  const response = await this.pythonInternshipService.sendPatientMessage({
    session_id: sessionId,
    student_message: studentMessage,
    context: {
      message_number: session.message_count,
      elapsed_time_minutes: this.calculateElapsedTime(session.started_at),
    },
    therapist_actions: [],  // Optional
  });

  // Check if important technique was learned in this message
  await this.detectAndSaveTechniques(
    session.internship_id,
    session.user_id,
    studentMessage,
    response.patient_response
  );

  return response;
}

private async detectAndSaveTechniques(
  internshipId: string,
  userId: string,
  studentMessage: string,
  patientResponse: string
) {
  const combinedText = `${studentMessage} ${patientResponse}`.toLowerCase();

  // Detect safe place installation
  if (
    combinedText.includes('lieu sûr') ||
    combinedText.includes('safe place') ||
    combinedText.includes('endroit sûr')
  ) {
    // Extract safe place description from patient response
    const safePlaceMatch = patientResponse.match(
      /(?:plage|forêt|jardin|montagne|chambre|maison).*?(?:\.|$)/i
    );
    
    if (safePlaceMatch) {
      await this.pythonInternshipService.updatePatientMemory({
        internship_id: internshipId,
        user_id: userId,
        technique_learned: 'safe_place',
        safe_place_details: safePlaceMatch[0],
      });
    }
  }

  // Detect container technique
  if (combinedText.includes('container') || combinedText.includes('coffre')) {
    await this.pythonInternshipService.updatePatientMemory({
      internship_id: internshipId,
      user_id: userId,
      technique_learned: 'container',
    });
  }

  // Detect trauma target identification
  if (combinedText.includes('cible') || combinedText.includes('target')) {
    // Extract trauma target details
    // (Implement based on your EMDR protocol)
  }
}
```

---

### Step 3: Update Session End Flow

```typescript
// src/modules/internship/internship-session.service.ts

async endSession(sessionId: string) {
  // 1. Get session data
  const session = await this.sessionModel.findOne({ session_id: sessionId });
  
  // 2. Generate comprehensive feedback
  const feedback = await this.pythonInternshipService.generateFeedback({
    case_id: session.case_id,
    session_data: {
      messages: session.conversation_history,
      session_duration_minutes: this.calculateDuration(session.started_at),
    },
    evaluation_criteria: this.getEvaluationCriteria(session.session_type),
  });

  // 3. Save session summary to cross-session memory
  await this.pythonInternshipService.saveSessionSummary({
    internship_id: session.internship_id,
    user_id: session.user_id,
    session_summary: {
      session_number: session.session_number,
      session_type: session.session_type,
      duration_minutes: this.calculateDuration(session.started_at),
      key_activities: this.extractKeyActivities(session.conversation_history),
      outcomes: feedback.feedback.executive_summary,
      student_skills_demonstrated: this.extractSkills(feedback.feedback.strengths),
      feedback_highlights: this.summarizeFeedback(feedback.feedback),
    },
  });

  // 4. End the session in Python AI
  await this.pythonInternshipService.endSession({ session_id: sessionId });

  return {
    success: true,
    feedback: feedback,
    session_number: session.session_number,
  };
}

private extractKeyActivities(conversationHistory: any[]): string[] {
  const activities = [];
  const fullText = conversationHistory.map(m => m.content).join(' ').toLowerCase();

  if (fullText.includes('lieu sûr') || fullText.includes('safe place')) {
    activities.push('safe_place_installation');
  }
  if (fullText.includes('sba') || fullText.includes('bilateral')) {
    activities.push('bilateral_stimulation');
  }
  if (fullText.includes('cible') || fullText.includes('target')) {
    activities.push('trauma_target_identification');
  }
  if (fullText.includes('désensibilisation') || fullText.includes('desensitization')) {
    activities.push('trauma_desensitization');
  }

  return activities;
}

private extractSkills(strengths: any[]): string[] {
  // Extract skill names from comprehensive feedback strengths
  return strengths.map(s => s.category).filter(Boolean);
}

private summarizeFeedback(feedback: any): string {
  // Create brief highlight string
  return `Score: ${feedback.overall_score}/100. ${feedback.strengths.length} strengths, ${feedback.areas_for_improvement.length} areas to improve.`;
}
```

---

### Step 4: Add Python Service Methods

```typescript
// src/modules/internship/python-internship.service.ts

async getInternshipMemory(internshipId: string, userId: string) {
  try {
    const response = await firstValueFrom(
      this.httpService.get(
        `${this.pythonApiUrl}/api/v1/internship/memory/${internshipId}/${userId}`
      )
    );
    return response.data;
  } catch (error) {
    this.logger.error(`Failed to get internship memory: ${error.message}`);
    return { found: false };
  }
}

async saveSessionSummary(request: {
  internship_id: string;
  user_id: string;
  session_summary: any;
}) {
  try {
    const response = await firstValueFrom(
      this.httpService.post(
        `${this.pythonApiUrl}/api/v1/internship/memory/session-summary`,
        request
      )
    );
    return response.data;
  } catch (error) {
    this.logger.error(`Failed to save session summary: ${error.message}`);
    throw error;
  }
}

async updatePatientMemory(request: {
  internship_id: string;
  user_id: string;
  technique_learned?: string;
  safe_place_details?: string;
  trauma_target?: any;
  sud_level?: number;
  bls_preference?: string;
}) {
  try {
    const response = await firstValueFrom(
      this.httpService.post(
        `${this.pythonApiUrl}/api/v1/internship/memory/update-patient-memory`,
        request
      )
    );
    return response.data;
  } catch (error) {
    this.logger.error(`Failed to update patient memory: ${error.message}`);
    throw error;
  }
}
```

---

### Step 5: Update Patient Initialization

The patient initialization endpoint now needs `internship_id` and `user_id`:

```typescript
// Update the DTO
export class PatientInitializeDto {
  @IsString()
  case_id: string;

  @IsObject()
  patient_profile: any;

  @IsObject()
  scenario_config: any;

  // NEW: Required for cross-session memory
  @IsString()
  internship_id: string;

  @IsString()
  user_id: string;
}
```

---

## 🎨 Frontend Integration

### Display Student Progress

```typescript
// components/StudentProgress.tsx

function StudentProgressDashboard({ internshipId, userId }: Props) {
  const [memory, setMemory] = useState(null);

  useEffect(() => {
    async function loadMemory() {
      const response = await fetch(
        `/api/internship/memory/${internshipId}/${userId}`
      );
      const data = await response.json();
      if (data.found) {
        setMemory(data.memory);
      }
    }
    loadMemory();
  }, [internshipId, userId]);

  if (!memory) return <div>Loading...</div>;

  return (
    <div className="progress-dashboard">
      <h2>Your Progress</h2>
      <div className="stats">
        <div className="stat">
          <h3>{memory.total_sessions}</h3>
          <p>Sessions Completed</p>
        </div>
        <div className="stat">
          <h3>{memory.patient_memory.techniques_learned.length}</h3>
          <p>Techniques Mastered</p>
        </div>
      </div>

      <div className="techniques-learned">
        <h3>Techniques You've Learned:</h3>
        <ul>
          {memory.patient_memory.techniques_learned.map((tech) => (
            <li key={tech}>
              <Check /> {tech.replace('_', ' ')}
            </li>
          ))}
        </ul>
      </div>

      {memory.patient_memory.safe_place_details && (
        <div className="safe-place">
          <h3>Patient's Safe Place:</h3>
          <p>{memory.patient_memory.safe_place_details}</p>
        </div>
      )}

      <div className="skills">
        <h3>Skills Demonstrated:</h3>
        <SkillsChart skills={memory.student_progress.skills_demonstrated} />
      </div>
    </div>
  );
}
```

---

## ✅ Testing Checklist

### Test Scenario: EMDR Safe Place Memory

**Session 1:**
1. Student starts internship session
2. Student guides patient to create safe place: "Imagine a peaceful beach"
3. Patient responds: "I see a quiet beach with warm sand and gentle waves"
4. System automatically detects and saves: `technique_learned: "safe_place"`, `safe_place_details: "quiet beach..."`
5. Session ends

**Session 2 (Next Day):**
1. Student starts new session in same internship
2. Student says: "Let's return to your safe place"
3. ✅ Patient should respond: "Yes, my quiet beach with the warm sand and gentle waves"
4. ❌ NOT: "I don't know what you mean by safe place"

---

### Test Scenario: Trauma Target Continuity

**Session 1:**
1. Identify trauma target: "Car accident, image of injured woman"
2. Baseline SUD: 8
3. Session ends

**Session 2:**
1. Student says: "Let's continue working on the car accident"
2. ✅ Patient remembers: "Yes, the image of the woman... it still affects me"
3. ✅ System knows baseline SUD was 8

---

## 📊 Database Schema Recommendations

Consider storing memory backups in MongoDB:

```typescript
// schemas/internship-memory.schema.ts
@Schema()
export class InternshipMemory {
  @Prop({ required: true })
  internship_id: string;

  @Prop({ required: true })
  user_id: string;

  @Prop({ type: Object })
  memory_snapshot: any;  // Full memory from Python AI

  @Prop({ default: Date.now })
  last_synced_at: Date;
}
```

Sync periodically:

```typescript
async syncMemoryToDatabase(internshipId: string, userId: string) {
  const memory = await this.pythonInternshipService.getInternshipMemory(
    internshipId,
    userId
  );

  if (memory.found) {
    await this.internshipMemoryModel.findOneAndUpdate(
      { internship_id: internshipId, user_id: userId },
      { memory_snapshot: memory.memory, last_synced_at: new Date() },
      { upsert: true }
    );
  }
}
```

---

## 🚀 Deployment

1. **Python AI is already updated** - changes are in `/opt/ai/ai-professor-python`
2. **No restart needed** - memory service is loaded dynamically
3. **Endpoints are live** - `/api/v1/internship/memory/*`
4. **Integrate NestJS** - follow steps above
5. **Test with real session** - use testing checklist

---

## 🔍 Monitoring & Debugging

### Check if memory is being saved:

```bash
# Python AI logs
pm2 logs ai-professor-python | grep "memory"
```

Look for:
```
Internship memory created | internship_id=... | user_id=...
Patient memory updated | technique_learned=safe_place
Session summary added | session_number=2
```

### Get memory via API:

```bash
curl http://localhost:8000/api/v1/internship/memory/{internship_id}/{user_id}
```

---

## 📞 Support

**Python AI Endpoints:**
- Memory: `/api/v1/internship/memory/*`
- Health: `/api/v1/internship/health`

**Documentation:**
- This Guide: `/opt/ai/ai-professor-python/CROSS_SESSION_MEMORY_INTEGRATION.md`
- API Docs: `http://localhost:8000/docs`

---

## 🎯 Summary

**3 Key Integration Points:**

1. **Session Start**: Get memory to show student their progress
2. **During Session**: Detect and save techniques as they're learned
3. **Session End**: Save comprehensive summary for next session

The Python AI handles all the complex memory logic. Your job is to call the 3 endpoints at the right times. That's it!

---

**Ready to integrate?** Start with Session End (easiest), then Session Start, then During Session auto-detection.
