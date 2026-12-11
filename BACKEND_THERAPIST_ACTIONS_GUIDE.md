# Backend Integration Guide - Therapist Actions

## Quick Start for NestJS Backend Team

### What Changed in Python AI API

The `/api/v1/internship/patient/message` endpoint now accepts an **optional** `therapist_actions` field.

---

## 1. Update Your NestJS DTO

**File:** Your patient message DTO

```typescript
export class PatientMessageDto {
  @IsString()
  @IsNotEmpty()
  session_id: string;

  @IsString()
  @IsNotEmpty()
  student_message: string;

  @IsObject()
  @IsNotEmpty()
  context: MessageContext;

  // NEW - OPTIONAL FIELD
  @IsArray()
  @IsString({ each: true })
  @IsOptional()
  therapist_actions?: string[];
}
```

---

## 2. Example Request to Python AI

**Without actions (backward compatible):**
```typescript
const response = await axios.post('http://localhost:8000/api/v1/internship/patient/message', {
  session_id: sessionId,
  student_message: "Can you tell me more?",
  context: {
    message_number: 10,
    elapsed_time_minutes: 15
  }
  // No therapist_actions - works fine!
});
```

**With actions:**
```typescript
const response = await axios.post('http://localhost:8000/api/v1/internship/patient/message', {
  session_id: sessionId,
  student_message: "I can see this is difficult for you.",
  context: {
    message_number: 5,
    elapsed_time_minutes: 8
  },
  therapist_actions: [
    "offered tissue",
    "maintained eye contact"
  ]
});
```

---

## 3. MongoDB Schema Update

Add therapist_actions to your conversation history:

```typescript
// In your MongoDB conversation history schema
{
  sessionId: ObjectId,
  messages: [
    {
      type: 'student',
      content: "I can see this is difficult for you.",
      therapist_actions: ["offered tissue", "maintained eye contact"],  // NEW
      timestamp: ISODate(),
      message_number: 5
    },
    {
      type: 'patient',
      content: "[takes tissue] Thank you... I'm sorry.",
      emotional_state: "sad_but_supported",
      rapport_level: 7,
      non_verbal_cues: ["wipes eyes", "grateful look"],
      timestamp: ISODate(),
      message_number: 6
    }
  ]
}
```

---

## 4. API Controller Update

```typescript
@Post('patient/message')
async sendPatientMessage(
  @Body() dto: PatientMessageDto
): Promise<PatientMessageResponse> {
  
  // Forward to Python AI (therapist_actions automatically included if present)
  const aiResponse = await this.httpService.post(
    `${this.pythonAiUrl}/api/v1/internship/patient/message`,
    {
      session_id: dto.session_id,
      student_message: dto.student_message,
      context: dto.context,
      therapist_actions: dto.therapist_actions || []  // Pass or empty array
    }
  ).toPromise();
  
  // Save to MongoDB with actions
  await this.conversationService.saveMessage({
    sessionId: dto.session_id,
    type: 'student',
    content: dto.student_message,
    therapist_actions: dto.therapist_actions,  // NEW
    timestamp: new Date(),
    message_number: dto.context.message_number
  });
  
  await this.conversationService.saveMessage({
    sessionId: dto.session_id,
    type: 'patient',
    content: aiResponse.data.patient_response,
    emotional_state: aiResponse.data.emotional_state,
    rapport_level: aiResponse.data.rapport_level,
    non_verbal_cues: aiResponse.data.non_verbal_cues,
    timestamp: new Date(),
    message_number: dto.context.message_number + 1
  });
  
  return aiResponse.data;
}
```

---

## 5. Supported Action Strings

**Your frontend can send any of these:**

```typescript
const VALID_ACTIONS = [
  // Comfort/Support
  "offered tissue",
  "offered water",
  
  // Eye Contact
  "maintained eye contact",
  "maintained supportive eye contact",
  
  // Nodding
  "nodded empathetically",
  "nodded supportively",
  
  // Body Language
  "leaned forward",
  "leaned forward (engaged)",
  "sat back",
  
  // Physical Touch (WARNING: Can be negative!)
  "gentle hand on shoulder",
  "offered supportive gesture"
];
```

---

## 6. How Actions Affect Rapport

The Python AI automatically adjusts rapport based on:
- **Emotional state** (sad patients appreciate tissue, angry patients don't like touch)
- **Current rapport level** (touch only appropriate with rapport 5+)
- **Action type** (practical gestures safer than physical contact)

**You don't need to calculate this** - the Python AI handles it!

---

## 7. Frontend API Contract

**Your frontend should send:**
```typescript
interface PatientMessageRequest {
  session_id: string;
  student_message: string;
  context: {
    message_number: number;
    elapsed_time_minutes: number;
  };
  therapist_actions?: string[];  // OPTIONAL
}
```

**It will receive (unchanged):**
```typescript
interface PatientMessageResponse {
  patient_response: string;
  clinical_signals: ClinicalSignal[];
  emotional_state: string;
  non_verbal_cues: string[];
  somatic_sensations: string[];
  behavioral_observations: string[];
  rapport_level: number;  // This may change based on actions!
  success: boolean;
  message: string;
}
```

---

## 8. Example Frontend Code Snippet

```typescript
// When student sends message with actions
const selectedActions = ['offered tissue', 'maintained eye contact'];

const response = await fetch('/api/patient/message', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    session_id: currentSessionId,
    student_message: messageInput.value,
    context: {
      message_number: conversationLength + 1,
      elapsed_time_minutes: sessionDuration
    },
    therapist_actions: selectedActions  // NEW
  })
});

const data = await response.json();

// Show patient response
displayPatientMessage(data.patient_response);

// Show rapport change if significant
if (Math.abs(data.rapport_level - previousRapport) > 0) {
  showRapportChange(previousRapport, data.rapport_level);
}
```

---

## 9. Testing Endpoints

**Test appropriate action:**
```bash
curl -X POST http://your-backend/api/patient/message \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "test-123",
    "student_message": "I understand this is hard.",
    "context": {"message_number": 5, "elapsed_time_minutes": 8},
    "therapist_actions": ["offered tissue"]
  }'
```

**Test without actions (backward compatible):**
```bash
curl -X POST http://your-backend/api/patient/message \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "test-123",
    "student_message": "Tell me more.",
    "context": {"message_number": 3, "elapsed_time_minutes": 5}
  }'
```

---

## 10. Validation Rules

**In your NestJS validator:**
```typescript
@IsArray()
@IsString({ each: true })
@ArrayMaxSize(5)  // Limit to 5 actions per message
@IsOptional()
@Transform(({ value }) => value || [])  // Default to empty array
therapist_actions?: string[];
```

---

## ✅ Deployment Checklist

- [ ] Update DTO to accept `therapist_actions?: string[]`
- [ ] Update MongoDB schema to store actions
- [ ] Forward actions to Python AI in POST request
- [ ] Save actions with message history
- [ ] Test with actions
- [ ] Test without actions (backward compatibility)
- [ ] Update API documentation
- [ ] Notify frontend team of new field

---

## 🚨 Important Notes

1. **Field is OPTIONAL** - Old requests without it must still work
2. **Empty array is OK** - `[]` or missing field both mean "no actions"
3. **No server-side validation needed** - Python AI handles all logic
4. **Rapport changes automatically** - You just pass the actions through
5. **Store in MongoDB** - Useful for analytics and replay

---

## 📞 Support

If you have questions about the Python AI integration:
1. Check `THERAPIST_ACTIONS_COMPLETE.md` for full details
2. Test directly against Python API: `http://localhost:8000/docs`
3. Review example scenarios in the complete guide

**Python AI is ready - just add the field to your NestJS backend!** ✅

