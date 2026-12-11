# Student Feedback - AI Improvements Plan

## Critical Issues from Student Testing

### 1. **AI Feels Repetitive & Static**
**Problem:**
- Advice becomes redundant as session progresses
- AI doesn't evolve until student responds exactly to prompts
- Same feedback given multiple times (e.g., "validate emotions", "acknowledge courage")

**Solution:**
- Track advice history per session
- Don't repeat advice already given in last 5 turns
- Recognize when advice has been applied
- Adaptive prompting based on student's actual actions

---

### 2. **Multi-Question Handling Issues**
**Problem:**
- "How was school with your friends?" flagged as 2 questions
- AI struggles with compound questions or rephrasing with context
- Doesn't recognize supportive language that adds context

**Solution:**
- Improve question parsing to recognize natural compound questions
- Distinguish between multiple questions vs. one question with context
- Recognize supportive phrases: "I understand that...", "To clarify..."

---

### 3. **Non-Verbal Communication Missing**
**Problem:**
- No way to convey non-verbal cues (patient crying, therapist giving tissue/water)
- Patient responses lack visible emotional displays

**Solution:**
- Enhanced patient responses already implemented (somatic sensations, behavioral observations)
- Add guidance for students on interpreting and responding to non-verbal cues
- Add "therapist actions" field for non-verbal responses

---

### 4. **Supervisor Too Directive**
**Problem:**
- Overly directive, limits essential anamnesis questions
- Pushes predefined explanations (e.g., "explain EMDR") over natural flow
- Unclear if referring to past actions or expected next steps

**Solution:**
- Make guidance more suggestive than directive
- Recognize when anamnesis is appropriate
- Clearly distinguish: "You did X well" vs "Consider doing Y next"

---

### 5. **Unclear Instructions**
**Problem:**
- "Give patient time to think" when responses take minutes anyway
- Terminology error: "reframing" vs "summarizing" in 4R method
- Instructions don't match written format reality

**Solution:**
- Context-aware instructions (written vs verbal format)
- Fix terminology to match clinical methods exactly
- Remove impractical instructions for written format

---

### 6. **AI Doesn't Recognize Applied Advice**
**Problem:**
- Keeps suggesting things already done
- Doesn't track what student has successfully applied

**Solution:**
- Session memory of given advice
- Recognition of successful implementation
- Progressive guidance that builds on what's working

---

## Implementation Priority

### Phase 1: Critical Fixes
1. ✅ Fix repetitive advice tracking
2. ✅ Improve multi-question parsing
3. ✅ Make supervisor less directive

### Phase 2: Enhancement
4. ✅ Add non-verbal action support
5. ✅ Fix terminology and instructions
6. ✅ Improve context awareness

---

