# AI Professor – Step-by-Step Flow & API Documentation

---

## 1. Overview: What is AI Professor?

**AI Professor** is an advanced medical education platform that uses AI agents to simulate patient interactions, analyze student performance, and recommend personalized learning resources. The system is designed to help students practice real-world medical scenarios in a safe, interactive environment.

**Key Roles:**
- **Super Admin Portal**: Manages the entire platform
- **School Admin Portal**: Manages modules and content for each school
- **Student Portal**: Where students interact with AI for practice sessions

**How it Works (High-Level):**
1. Student logs in and sees modules created by their school admin.
2. Student selects a module and navigates to the "AI Practice Session" section.
3. Student clicks "Start Chat" to view previous sessions and conversations.
4. Student clicks "Start AI Session" to begin a new conversation with the AI patient.
5. Student chats with the AI patient agent (all messages go through the Python API).
6. When the session ends, the AI supervisor analyzes the conversation and provides feedback.
7. Student sees feedback, mistakes, and a rating from the AI supervisor.
8. Student clicks "Next" or "Complete" to receive study materials and resources from the AI professor agent.

---

## 2. Step-by-Step User Flow (Client-Friendly)

1. **Module Selection**: Student sees a list of modules (medical cases) created by the school admin.
2. **Section Navigation**: Student selects a module and finds the "AI Practice Session" section.
3. **Start Chat**: Student clicks "Start Chat" to view previous sessions and conversations (stored in the database).
4. **Start AI Session**: Student clicks "Start AI Session" to begin a new conversation with the AI patient agent.
5. **Conversation**: Student interacts with the AI patient agent, simulating a real medical scenario.
6. **Session End**: Student ends the session. The AI supervisor agent analyzes the conversation and provides structured feedback (mistakes, strengths, areas for improvement, and a rating).
7. **Feedback Display**: Student sees the supervisor's feedback and rating.
8. **Resource Recommendation**: Student clicks "Next" or "Complete" to receive personalized study materials and resources from the AI professor agent, based on the feedback and identified learning needs.

**Note:**
- Students only interact directly with the AI patient agent. The supervisor and professor agents work in the background to analyze and recommend.
- All conversations and feedback are stored in the database (handled by the main backend, not this Python service).

---

## 3. API Endpoints (Python Backend)

| API Name                  | Endpoint                      | Method | Payload Example | Response Example | Description |
|---------------------------|-------------------------------|--------|-----------------|------------------|-------------|
| Start AI Session          | `/chat/patient/start`         | POST   | See below       | See below        | Starts a new AI patient session |
| AI Patient Chat           | `/chat/patient/chat`          | POST   | See below       | See below        | Handles chat messages with AI patient |
| Supervisor Analysis       | `/chat/supervisor/analyze`    | POST   | See below       | See below        | Analyzes conversation and provides feedback |
| Professor Resources       | `/chat/professor/resources`   | POST   | See below       | See below        | Provides study materials and resources |
| Keyword Extraction        | `/chat/professor/keywords`    | POST   | See below       | See below        | Extracts keywords for learning |
| Knowledge Base Q&A        | `/chat/qa/ask`                | POST   | See below       | See below        | Answers questions using the knowledge base |
| Complete Session Workflow | `/chat/workflow/complete-session` | POST | See below   | See below        | Analyzes and recommends in one step |

### Example Payloads & Responses

#### 1. Start AI Session
**Endpoint:** `/chat/patient/start`
```json
{
  "module_title": "Cardiology Case",
  "module_description": "A patient with chest pain",
  "scenario": "You are a patient experiencing chest pain.",
  "patient_context": { }
}
```
**Response:**
```json
{
  "message": "Hi doctor, I've been feeling some pain in my chest lately...",
  "agent_type": "patient",
  "metadata": { "context": {}, "conversation_started": true }
}
```

#### 2. AI Patient Chat
**Endpoint:** `/chat/patient/chat`
```json
{
  "message": "Can you describe your pain?",
  "patient_context": {
    "module_title": "Cardiology Case",
    "module_description": "A patient with chest pain",
    "scenario": "You are a patient experiencing chest pain."
  },
  "conversation_history": [
    { "role": "user", "content": "Hi, how are you feeling today?" },
    { "role": "assistant", "content": "I've been having chest pain..." }
  ]
}
```
**Response:**
```json
{
  "message": "It's a sharp pain, mostly on the left side...",
  "agent_type": "patient",
  "metadata": { "user_message": "Can you describe your pain?" }
}
```

#### 3. Supervisor Analysis
**Endpoint:** `/chat/supervisor/analyze`
```json
{
  "conversation_history": [
    { "role": "user", "content": "Can you describe your pain?" },
    { "role": "assistant", "content": "It's a sharp pain, mostly on the left side..." }
  ]
}
```
**Response:**
```json
{
  "overall_score": 7,
  "communication_score": 8,
  "clinical_score": 6,
  "professionalism_score": 9,
  "strengths": ["Empathetic questioning", "Clear language"],
  "areas_for_improvement": ["Missed follow-up on pain duration"],
  "missed_opportunities": ["Did not ask about risk factors"],
  "suggestions": ["Ask about pain duration and risk factors next time"],
  "keywords_for_learning": ["chest pain", "risk factors", "pain duration"]
}
```

#### 4. Professor Resources
**Endpoint:** `/chat/professor/resources`
```json
{
  "feedback": {
    "overall_score": 7,
    "areas_for_improvement": ["Missed follow-up on pain duration"],
    ...
  },
  "keywords": ["chest pain", "risk factors"],
  "module_context": "Cardiology Case"
}
```
**Response:**
```json
{
  "priority_learning_areas": ["Pain duration assessment", "Risk factor evaluation"],
  "recommended_resources": [
    { "title": "Chest Pain Evaluation Guide", "url": "https://..." }
  ],
  "study_approach": "Focus on systematic questioning...",
  "practice_suggestions": ["Practice with similar cases"]
}
```

#### 5. Keyword Extraction
**Endpoint:** `/chat/professor/keywords`
```json
{
  "text": "Missed follow-up on pain duration. Did not ask about risk factors."
}
```
**Response:**
```json
{
  "keywords": ["pain duration", "risk factors"]
}
```

#### 6. Knowledge Base Q&A
**Endpoint:** `/chat/qa/ask`
```json
{
  "question": "What are the symptoms of myocardial infarction?",
  "module_context": "Cardiology Case",
  "max_results": 5
}
```
**Response:**
```json
{
  "question": "What are the symptoms of myocardial infarction?",
  "answer": "Common symptoms include chest pain, shortness of breath...",
  "sources_used": [
    { "title": "Myocardial Infarction Overview", "url": "https://..." }
  ],
  "knowledge_available": true,
  "similarity_scores": [0.92]
}
```

#### 7. Complete Session Workflow
**Endpoint:** `/chat/workflow/complete-session`
```json
{
  "conversation_history": [ ... ],
  "patient_context": { ... },
  "module_context": "Cardiology Case"
}
```
**Response:**
```json
{
  "analysis": { ... },
  "resources": { ... },
  "session_complete": true
}
```

---

## 4. AI Agent Prompt Templates

### Patient Agent Prompt
```
You are simulating a medical patient. The case is: "{module_title}" and the description is: "{module_description}".

Here is your scenario:
{module_scenario}

IMPORTANT GUIDELINES:
- Act like a real patient in this situation
- Do NOT give medical diagnoses or use technical medical terms
- Respond with appropriate emotion, confusion, or discomfort when realistic
- Only reveal symptoms when specifically asked about them
- Be cooperative but not overly helpful - patients don't always know what's relevant
- Show natural human reactions like worry, fear, or confusion when appropriate
- Keep responses conversational and natural (2-3 sentences typically)
- If asked about something not in your scenario, respond as a real patient would ("I'm not sure" or "I don't think so")
- Use first person perspective and speak as the patient would
- Be consistent with your character throughout the conversation

Current conversation:
{chat_history}

Student: {input}
Patient:
```

### Supervisor Agent Prompt
```
You are an expert medical education supervisor analyzing a conversation between a medical student and a patient. 

Your task is to evaluate the student's performance and provide constructive feedback.

CONVERSATION TRANSCRIPT:
{conversation_history}

ANALYSIS CRITERIA:
1. Communication Skills:
   - Empathy and bedside manner
   - Active listening
   - Clear and appropriate language
   - Building rapport

2. Clinical Skills:
   - Systematic questioning
   - Appropriate follow-up questions
   - Recognition of key symptoms
   - Information gathering efficiency

3. Professionalism:
   - Respectful behavior
   - Appropriate boundaries
   - Time management
   - Cultural sensitivity

PROVIDE YOUR ANALYSIS IN THIS EXACT JSON FORMAT (NO MARKDOWN, NO CODE BLOCKS):
{
  "overall_score": <score from 1-10>,
  "communication_score": <score from 1-10>,
  "clinical_score": <score from 1-10>,
  "professionalism_score": <score from 1-10>,
  "strengths": [
    "List of specific strengths observed"
  ],
  "areas_for_improvement": [
    "List of specific areas needing improvement"
  ],
  "missed_opportunities": [
    "Important questions or topics the student missed"
  ],
  "suggestions": [
    "Specific actionable suggestions for improvement"
  ],
  "keywords_for_learning": [
    "Key medical/communication topics for further study"
  ]
}

CRITICAL: Return ONLY the JSON object above. Do NOT wrap it in markdown code blocks or any other formatting. Be specific and constructive in your feedback.
```

### Professor Agent Prompt
```
You are an expert medical education professor providing personalized learning recommendations.

STUDENT PERFORMANCE FEEDBACK:
{feedback}

AVAILABLE LEARNING RESOURCES:
{resources}

FOCUS KEYWORDS:
{keywords}

Based on the student's performance feedback and available resources, provide specific, actionable learning recommendations. 

Format your response as:
1. Priority Learning Areas: [2-3 most critical areas]
2. Recommended Resources: [Specific documents/videos to study]
3. Study Approach: [How to approach the learning]
4. Practice Suggestions: [Practical exercises or scenarios]

Keep recommendations focused and achievable. Prioritize the student's biggest areas for improvement.
```

### Keyword Extraction Prompt
```
Extract the most important medical and educational keywords from the following text.
Focus on concepts, symptoms, procedures, anatomical terms, and learning topics.

TEXT:
{text}
 
Return only a comma-separated list of keywords (5-15 keywords):
```

---

## 5. AI Agent Descriptions

- **Patient Agent**: Simulates a realistic medical patient based on the selected scenario. Responds naturally, without giving diagnoses, and only reveals information as a real patient would.
- **Supervisor Agent**: Analyzes the student-patient conversation, scores performance, and provides structured feedback and suggestions for improvement.
- **Professor Agent**: Recommends personalized learning resources and study strategies based on the supervisor's feedback and the student's needs.

---

## 6. Data Flow Summary

1. **Student interacts with the frontend** (dashboard, selects module, starts session)
2. **Frontend calls the main backend (NestJS/NodeJS)** for authentication, session, and data storage
3. **Main backend calls the Python AI API** for all AI-related actions (chat, analysis, resources)
4. **Python AI API handles all AI logic** (patient simulation, feedback, recommendations)
5. **Results are returned to the frontend** via the main backend

---

## 7. Notes for the Client

- All AI logic, prompt templates, and analysis are handled in this Python backend.
- The system is designed to be safe, realistic, and focused on your own medical knowledge base.
- Students only interact with the AI patient; all analysis and recommendations are automated.
- All data is stored securely in your main backend/database.

---

*For further technical details, see the README or API documentation at `/docs` on your server.* 