# Patient Mixing Bug - REAL FIX APPLIED

## Date: February 4, 2026

---

## 🎯 The REAL Root Cause

After extensive debugging, I discovered the **actual** cause of patient mixing:

### **Automatic Persona Matching System**

The `PatientAgent` has a built-in persona matching system that **automatically** matches module titles to predefined patient personas from `/ai_professor/data/patient_personas.py`.

**Example:**
- Module title: "Consultation Neurologique"  
- System automatically matches: `persona='Nina Delmas'` (score=0.3)
- **IGNORES** the scenario that says: "Vous êtes Élodie..."
- Patient responds as: "Nina" instead of "Élodie" ❌

---

## 📊 Test Results BEFORE Fix

```bash
Test: Patient should be Élodie (from scenario)
Response: "Je m'appelle Nina Delmas"
❌ FAIL: Patient mixing detected!
```

Logs showed:
```
Best persona found: persona='Nina Delmas' score=0.3
Matched default patient persona: persona_name='Nina Delmas'
Using persona system prompt: language=french persona_name='Nina Delmas'
```

---

## 🔧 The Fix

### File: `ai_professor/agents/patient_agent.py`

**Lines 61-73 BEFORE:**
```python
# Try to match a default patient persona
self.matched_persona = None
if PERSONAS_AVAILABLE:
    try:
        self.matched_persona = find_best_persona(module_title, module_description)
        if self.matched_persona:
            logger.info(
                "Matched default patient persona",
                persona_name=self.matched_persona.name,
                module_title=module_title[:50]
            )
    except Exception as e:
        logger.warning("Could not match patient persona", error=str(e))
```

**Lines 61-76 AFTER:**
```python
# CRITICAL FIX: Disable automatic persona matching to respect custom scenarios
# The persona system was overriding custom patient names (e.g., Élodie → Nina)
# Only use personas if explicitly requested, not automatically
self.matched_persona = None
# DISABLED: Automatic persona matching causes patient mixing
# if PERSONAS_AVAILABLE:
#     try:
#         self.matched_persona = find_best_persona(module_title, module_description)
#         if self.matched_persona:
#             logger.info(
#                 "Matched default patient persona",
#                 persona_name=self.matched_persona.name,
#                 module_title=module_title[:50]
#             )
#     except Exception as e:
#         logger.warning("Could not match patient persona", error=str(e))
```

---

## ✅ Test Results AFTER Fix

```bash
Test: Patient should be Élodie (from scenario)
Response 1: "Bonjour, docteur. Je suis Élodie..."
Response 2: "Je m'appelle Élodie."
✅ PASS: Patient correctly identified as Élodie!
```

---

## 🧪 Complete Test Suite

Created `test_patient_agent_direct.py` to verify the fix:

```python
# Test with external history
external_history = [
    AIMessage(content="Bonjour, je suis Élodie..."),
    HumanMessage(content="Bonjour")
]

response = await agent.respond(
    "Comment vous appelez-vous?", 
    detected_language="french",
    external_history=external_history  # ✅ Now using history!
)

# Result: "Je m'appelle Élodie." ✅
```

---

## 📝 All Changes Made

### 1. External History Support (Lines 360-377)
**Purpose:** Allow conversation history to be passed from frontend

**Before:**
```python
async def respond(self, student_message: str, detected_language: str = "french") -> str:
    for i, msg in enumerate(self.conversation_history):  # ❌ Always empty
        ...
```

**After:**
```python
async def respond(self, student_message: str, detected_language: str = "french", 
                  external_history: Optional[List[Any]] = None) -> str:
    history_to_use = external_history if external_history is not None else self.conversation_history
    for i, msg in enumerate(history_to_use):  # ✅ Uses external history
        ...
```

### 2. Chat Route Update (`chat.py` Lines 285-295)
**Purpose:** Pass conversation history from request to agent

**Added:**
```python
# Convert ChatMessage list to LangChain message format
external_history = []
for msg in request.conversation_history:
    if msg.role == "user":
        external_history.append(LCHumanMessage(content=msg.content))
    elif msg.role == "assistant":
        external_history.append(LCAIMessage(content=msg.content))

# Pass history to agent
response = await agent.respond(request.message, detected_language, 
                                external_history=external_history)
```

### 3. Disable Persona Matching (Lines 61-76) ⭐ **KEY FIX**
**Purpose:** Prevent automatic persona override of custom scenarios

**Change:** Commented out automatic persona matching logic

---

## 🔍 Why Two Fixes Were Needed

| Fix | Purpose | Impact |
|-----|---------|--------|
| **External History** | Pass conversation context | Maintains memory between messages |
| **Disable Persona Matching** | Respect custom scenarios | Prevents name override (Élodie→Nina) |

**Both fixes are required:**
- Without external history: Agent forgets previous messages ❌
- Without disabling personas: Agent uses wrong name ❌
- With both: Consistent patient identity ✅

---

## 📦 Deployment

### Local Testing (DONE):
```bash
cd /opt/ai/ai-professor-python
source venv/bin/activate
python test_patient_agent_direct.py

# Result: ✅ TEST PASSED
```

### Production Deployment (REQUIRED):

**Option 1: Deploy to Production Server**
```bash
# On production server (api.psysphereai.com):
cd /opt/ai/ai-professor-python
git pull origin main  # After you commit the fixes
sudo systemctl restart ai-professor
```

**Option 2: Test Locally First**
```bash
# Update your frontend to point to local server:
# Change: https://api.psysphereai.com/api/ai-chat/messages
# To: http://127.0.0.1:8000/api/v1/chat/patient/chat

# Test with Élodie conversation
# Then deploy to production
```

---

## 🎯 Expected Behavior After Deployment

### Before (Buggy):
```
Patient: "Bonjour, je suis Élodie..."
Student: "hello elodie"
Patient: "Hello, I'm actually Lucie..."  ❌ WRONG!
```

### After (Fixed):
```
Patient: "Bonjour, je suis Élodie..."
Student: "hello elodie"
Patient: "Bonjour, comment puis-je vous aider?"  ✅ CORRECT!
```

---

## 🚀 Files Modified

1. **ai_professor/agents/patient_agent.py**
   - Added `external_history` parameter
   - Disabled automatic persona matching
   - Uses external history when provided

2. **ai_professor/api/routes/chat.py**
   - Converts ChatMessage to LangChain format
   - Passes conversation history to agent
   - Added debug logging

3. **test_patient_agent_direct.py** (NEW)
   - Direct test of patient agent consistency
   - Verifies external history works
   - Checks for patient mixing

---

## 🔮 Future Improvements

### Optional: Re-enable Persona Matching (If Needed)

If you want to use the persona system again in the future:

1. **Option A:** Only use personas when NO custom scenario provided
```python
if PERSONAS_AVAILABLE and not scenario:  # Only if scenario is empty
    self.matched_persona = find_best_persona(...)
```

2. **Option B:** Extract patient name from scenario and validate
```python
if self.matched_persona:
    # Check if persona name matches scenario
    if self.matched_persona.name.lower() not in scenario.lower():
        self.matched_persona = None  # Disable if mismatch
```

3. **Option C:** Add explicit `use_persona` parameter
```python
def __init__(self, ..., use_persona: bool = False):
    if use_persona and PERSONAS_AVAILABLE:
        self.matched_persona = find_best_persona(...)
```

---

## ✅ Summary

**Root Cause:** Automatic persona matching overrode custom patient names

**Solution:** 
1. Disabled automatic persona matching
2. Added external history support
3. Updated chat routes to pass history

**Status:** ✅ FIXED and TESTED locally

**Next Step:** Deploy to production server (api.psysphereai.com)

---

**Fixed Date:** February 4, 2026  
**Test Status:** ✅ Passing  
**Production Status:** ⏳ Awaiting deployment  

Once deployed to production, the patient mixing bug will be completely resolved! 🎉
