# Frontend Integration Guide - Therapist Actions

## Quick Start for Frontend Team

The AI backend now supports **non-verbal therapist actions** that students can indicate during patient interactions. This adds a new dimension of realism and teaching value to the simulation.

---

## 1. UI Components to Add

### Action Button Panel

**Location:** Below the message input box, above the send button

```typescript
interface TherapistAction {
  id: string;
  value: string;        // What gets sent to API
  label: string;        // What student sees
  emoji: string;        // Visual indicator
  category: 'comfort' | 'engagement' | 'space' | 'touch';
  requiresRapport?: number;  // Minimum rapport for warning
}

const THERAPIST_ACTIONS: TherapistAction[] = [
  // Comfort Actions (usually safe)
  {
    id: 'tissue',
    value: 'offered tissue',
    label: 'Offer tissue',
    emoji: '🧻',
    category: 'comfort'
  },
  {
    id: 'water',
    value: 'offered water',
    label: 'Offer water',
    emoji: '💧',
    category: 'comfort'
  },
  
  // Engagement Actions (safe)
  {
    id: 'eye_contact',
    value: 'maintained eye contact',
    label: 'Maintain eye contact',
    emoji: '👁️',
    category: 'engagement'
  },
  {
    id: 'nod_empathy',
    value: 'nodded empathetically',
    label: 'Nod empathetically',
    emoji: '👍',
    category: 'engagement'
  },
  {
    id: 'lean_forward',
    value: 'leaned forward',
    label: 'Lean forward (engaged)',
    emoji: '↗️',
    category: 'engagement'
  },
  
  // Space Actions (for difficult moments)
  {
    id: 'sit_back',
    value: 'sat back',
    label: 'Sit back (give space)',
    emoji: '⬅️',
    category: 'space'
  },
  
  // Touch Actions (REQUIRES GOOD RAPPORT)
  {
    id: 'shoulder',
    value: 'gentle hand on shoulder',
    label: 'Hand on shoulder',
    emoji: '🤝',
    category: 'touch',
    requiresRapport: 5  // Show warning if rapport < 5
  }
];
```

---

## 2. Action Selection UI

### Basic Implementation

```tsx
import React, { useState } from 'react';

interface ActionButtonProps {
  action: TherapistAction;
  selected: boolean;
  currentRapport: number;
  onToggle: (actionValue: string) => void;
}

const ActionButton: React.FC<ActionButtonProps> = ({ 
  action, 
  selected, 
  currentRapport,
  onToggle 
}) => {
  const showWarning = action.requiresRapport && currentRapport < action.requiresRapport;
  
  return (
    <button
      className={`action-btn ${selected ? 'selected' : ''} ${showWarning ? 'warning' : ''}`}
      onClick={() => onToggle(action.value)}
      title={showWarning ? '⚠️ This action may be inappropriate with low rapport' : action.label}
    >
      <span className="emoji">{action.emoji}</span>
      <span className="label">{action.label}</span>
      {showWarning && <span className="warning-icon">⚠️</span>}
    </button>
  );
};

const TherapistActionPanel: React.FC<{
  currentRapport: number;
  onActionsChange: (actions: string[]) => void;
}> = ({ currentRapport, onActionsChange }) => {
  const [selectedActions, setSelectedActions] = useState<string[]>([]);
  
  const toggleAction = (actionValue: string) => {
    setSelectedActions(prev => {
      const newActions = prev.includes(actionValue)
        ? prev.filter(a => a !== actionValue)
        : [...prev, actionValue];
      
      onActionsChange(newActions);
      return newActions;
    });
  };
  
  return (
    <div className="therapist-actions-panel">
      <h4>Non-verbal Actions (Optional)</h4>
      <div className="actions-grid">
        {THERAPIST_ACTIONS.map(action => (
          <ActionButton
            key={action.id}
            action={action}
            selected={selectedActions.includes(action.value)}
            currentRapport={currentRapport}
            onToggle={toggleAction}
          />
        ))}
      </div>
      {selectedActions.length > 0 && (
        <div className="selected-actions">
          Selected: {selectedActions.length} action(s)
        </div>
      )}
    </div>
  );
};
```

### CSS Styling

```css
.therapist-actions-panel {
  margin: 16px 0;
  padding: 16px;
  background: #f8f9fa;
  border-radius: 8px;
  border: 1px solid #e0e0e0;
}

.therapist-actions-panel h4 {
  margin: 0 0 12px 0;
  font-size: 14px;
  color: #666;
  font-weight: 500;
}

.actions-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
  gap: 8px;
}

.action-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 12px 8px;
  border: 2px solid #ddd;
  border-radius: 6px;
  background: white;
  cursor: pointer;
  transition: all 0.2s;
  position: relative;
}

.action-btn:hover {
  border-color: #4CAF50;
  background: #f0f8f0;
}

.action-btn.selected {
  border-color: #4CAF50;
  background: #e8f5e9;
  font-weight: 500;
}

.action-btn.warning {
  border-color: #ff9800;
}

.action-btn.warning:hover {
  background: #fff3e0;
}

.action-btn .emoji {
  font-size: 24px;
  margin-bottom: 4px;
}

.action-btn .label {
  font-size: 12px;
  text-align: center;
  color: #333;
}

.action-btn .warning-icon {
  position: absolute;
  top: 4px;
  right: 4px;
  font-size: 16px;
}

.selected-actions {
  margin-top: 12px;
  padding: 8px;
  background: #e8f5e9;
  border-radius: 4px;
  font-size: 12px;
  color: #2e7d32;
  text-align: center;
}
```

---

## 3. Integration with Message Sending

### Updated Message Component

```tsx
const PatientInteraction: React.FC = () => {
  const [message, setMessage] = useState('');
  const [selectedActions, setSelectedActions] = useState<string[]>([]);
  const [currentRapport, setCurrentRapport] = useState(5);
  const [messageNumber, setMessageNumber] = useState(0);
  const [sessionStartTime] = useState(new Date());
  
  const handleSendMessage = async () => {
    if (!message.trim()) return;
    
    const elapsedMinutes = Math.floor(
      (new Date().getTime() - sessionStartTime.getTime()) / 60000
    );
    
    try {
      const response = await fetch('/api/patient/message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          student_message: message,
          context: {
            message_number: messageNumber + 1,
            elapsed_time_minutes: elapsedMinutes
          },
          therapist_actions: selectedActions  // NEW!
        })
      });
      
      const data = await response.json();
      
      // Show patient response
      addMessage({
        type: 'patient',
        content: data.patient_response,
        emotional_state: data.emotional_state,
        non_verbal_cues: data.non_verbal_cues,
        rapport_level: data.rapport_level
      });
      
      // Show rapport change if significant
      const rapportChange = data.rapport_level - currentRapport;
      if (rapportChange !== 0) {
        showRapportFeedback(rapportChange);
      }
      
      // Update state
      setCurrentRapport(data.rapport_level);
      setMessageNumber(prev => prev + 1);
      setMessage('');
      setSelectedActions([]);  // Clear selected actions
      
    } catch (error) {
      console.error('Error sending message:', error);
    }
  };
  
  return (
    <div className="patient-interaction">
      {/* Conversation display */}
      <ConversationDisplay />
      
      {/* Input area */}
      <div className="input-area">
        <textarea
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="Type your message to the patient..."
          rows={3}
        />
        
        {/* Action selection panel */}
        <TherapistActionPanel
          currentRapport={currentRapport}
          onActionsChange={setSelectedActions}
        />
        
        <button 
          onClick={handleSendMessage}
          disabled={!message.trim()}
          className="send-btn"
        >
          Send Message
        </button>
      </div>
    </div>
  );
};
```

---

## 4. Showing Rapport Changes

### Rapport Change Notification

```tsx
interface RapportFeedbackProps {
  change: number;
  reason?: string;
}

const RapportFeedback: React.FC<RapportFeedbackProps> = ({ change, reason }) => {
  if (change === 0) return null;
  
  const isPositive = change > 0;
  
  return (
    <div className={`rapport-feedback ${isPositive ? 'positive' : 'negative'}`}>
      <span className="icon">{isPositive ? '📈' : '📉'}</span>
      <span className="text">
        Rapport {isPositive ? 'increased' : 'decreased'} by {Math.abs(change)}
      </span>
      {reason && <span className="reason"> - {reason}</span>}
    </div>
  );
};
```

### CSS

```css
.rapport-feedback {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  border-radius: 4px;
  font-size: 13px;
  margin: 8px 0;
  animation: slideIn 0.3s ease-out;
}

.rapport-feedback.positive {
  background: #e8f5e9;
  color: #2e7d32;
  border-left: 4px solid #4caf50;
}

.rapport-feedback.negative {
  background: #ffebee;
  color: #c62828;
  border-left: 4px solid #f44336;
}

@keyframes slideIn {
  from {
    opacity: 0;
    transform: translateY(-10px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}
```

---

## 5. Displaying Patient's Reaction to Actions

When the patient response acknowledges actions, highlight it:

```tsx
const PatientMessage: React.FC<{ message: PatientMessageData }> = ({ message }) => {
  // Check if response mentions actions taken
  const mentionsAction = (text: string) => {
    const actionKeywords = ['takes tissue', 'takes water', 'pulls away', 'nods back', 'thank you'];
    return actionKeywords.some(keyword => text.toLowerCase().includes(keyword));
  };
  
  const hasActionAcknowledgment = mentionsAction(message.content);
  
  return (
    <div className="patient-message">
      <div className={`message-content ${hasActionAcknowledgment ? 'with-action' : ''}`}>
        {message.content}
      </div>
      
      {hasActionAcknowledgment && (
        <div className="action-acknowledgment-badge">
          🎭 Reacted to your actions
        </div>
      )}
      
      <div className="message-metadata">
        <span className="emotional-state">{message.emotional_state}</span>
        <span className="rapport-level">Rapport: {message.rapport_level}/10</span>
      </div>
    </div>
  );
};
```

---

## 6. Example User Flow

### Step-by-Step

1. **Student types message**: "I can see this is very difficult for you."
2. **Student selects actions**: 
   - Clicks "Offer tissue" 🧻
   - Clicks "Maintain eye contact" 👁️
3. **Student clicks Send**
4. **API request sent**:
   ```json
   {
     "student_message": "I can see this is very difficult for you.",
     "therapist_actions": ["offered tissue", "maintained eye contact"]
   }
   ```
5. **Patient responds**: "[takes tissue and wipes eyes] Thank you... I'm sorry, I didn't mean to get so emotional."
6. **Rapport increases**: 5 → 7 (+2)
7. **UI shows**:
   - Patient message with acknowledgment badge
   - Rapport change notification: "📈 Rapport increased by 2"
   - Action buttons reset to unselected

---

## 7. Mobile Responsive Design

```css
@media (max-width: 768px) {
  .actions-grid {
    grid-template-columns: repeat(2, 1fr);
    gap: 6px;
  }
  
  .action-btn {
    padding: 8px 6px;
  }
  
  .action-btn .emoji {
    font-size: 20px;
  }
  
  .action-btn .label {
    font-size: 11px;
  }
}

@media (max-width: 480px) {
  .therapist-actions-panel {
    padding: 12px;
  }
  
  .actions-grid {
    grid-template-columns: 1fr;
  }
}
```

---

## 8. Accessibility

```tsx
const ActionButton: React.FC<ActionButtonProps> = ({ action, selected, onToggle }) => {
  return (
    <button
      className={`action-btn ${selected ? 'selected' : ''}`}
      onClick={() => onToggle(action.value)}
      aria-pressed={selected}
      aria-label={`${action.label}${selected ? ' (selected)' : ''}`}
      role="checkbox"
    >
      <span className="emoji" aria-hidden="true">{action.emoji}</span>
      <span className="label">{action.label}</span>
    </button>
  );
};
```

---

## 9. Analytics to Track

Consider logging:
```typescript
// Track action usage
analytics.track('therapist_action_selected', {
  action: action.value,
  currentRapport: currentRapport,
  emotionalState: patientEmotionalState,
  messageNumber: messageNumber
});

// Track action outcomes
analytics.track('therapist_action_outcome', {
  actions: selectedActions,
  rapportChange: newRapport - oldRapport,
  patientAcknowledged: hasActionAcknowledgment,
  emotionalState: patientEmotionalState
});
```

---

## 10. Testing Checklist

- [ ] Action buttons render correctly
- [ ] Can select/deselect multiple actions
- [ ] Warning shows for touch actions when rapport < 5
- [ ] Selected actions sent with message
- [ ] Actions reset after message sent
- [ ] Rapport changes displayed
- [ ] Patient responses acknowledge actions
- [ ] Works on mobile devices
- [ ] Keyboard accessible
- [ ] Screen reader compatible

---

## 🎨 Design Tips

1. **Visual Hierarchy**: Actions are secondary to the message - don't make them too prominent
2. **Color Coding**: Green for safe actions, orange for potentially risky
3. **Feedback**: Always show what actions were taken and their effect
4. **Progressive Disclosure**: Can collapse action panel for advanced users
5. **Tooltips**: Add helpful hints about when to use each action

---

## 📱 Example Screenshots/Wireframes

```
┌─────────────────────────────────────────┐
│ Patient: [tearful] I just can't cope... │
│ Emotional State: Sad                     │
│ Rapport: 5/10                            │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│ Your message:                            │
│ ┌─────────────────────────────────────┐ │
│ │ I can see this is very difficult    │ │
│ │ for you. Take your time.            │ │
│ └─────────────────────────────────────┘ │
│                                          │
│ Non-verbal Actions (Optional)            │
│ ┌────────┬────────┬────────┬────────┐  │
│ │ 🧻     │ 💧     │ 👁️     │ 👍     │  │
│ │ Tissue │ Water  │ Eye    │ Nod    │  │
│ │ [✓]    │        │ [✓]    │        │  │
│ └────────┴────────┴────────┴────────┘  │
│                                          │
│           [Send Message]                 │
└─────────────────────────────────────────┘

        ↓ After sending ↓

┌─────────────────────────────────────────┐
│ Patient: [takes tissue and wipes eyes]  │
│ Thank you... I appreciate your patience.│
│ 🎭 Reacted to your actions              │
│ Emotional State: Sad but supported       │
│ Rapport: 7/10                            │
│                                          │
│ 📈 Rapport increased by 2                │
└─────────────────────────────────────────┘
```

---

## ✅ Summary

The frontend needs to:
1. Add action selection buttons (optional UI element)
2. Send selected actions with each message
3. Show patient's reaction to actions
4. Display rapport changes
5. Warn about potentially inappropriate actions

**The backend handles all the logic** - you just need the UI! 🎨

