# 🎨 Frontend Integration Guide - AI Internship Improvements

## Overview

The backend AI has been significantly upgraded with new features that dramatically improve the student learning experience. This guide provides **complete implementation details** for the frontend team to integrate these improvements.

---

## 🎯 Integration Priority Matrix

| Feature | Priority | Impact | Effort | Timeline |
|---------|----------|--------|--------|----------|
| **Non-Verbal Cues Display** | 🔴 HIGH | Very High | Low | 1-2 days |
| **Student Progress Dashboard** | 🔴 HIGH | Very High | Medium | 2-3 days |
| **Session Continuity Indicator** | 🟡 MEDIUM | High | Low | 1 day |
| **Therapist Action Buttons** | 🟢 LOW | Medium | Medium | 1-2 days |
| **Skills Progress Charts** | 🟢 LOW | Medium | High | 2-3 days |

**Recommended Approach:** Implement in priority order. High-priority features provide immediate value with minimal effort.

---

## Table of Contents

1. [Non-Verbal Cues Display](#1-non-verbal-cues-display-)
2. [Student Progress Dashboard](#2-student-progress-dashboard-)
3. [Session Continuity Indicator](#3-session-continuity-indicator-)
4. [Therapist Action Buttons](#4-therapist-action-buttons-)
5. [API Reference](#5-api-reference)
6. [Testing Checklist](#6-testing-checklist)
7. [Troubleshooting](#7-troubleshooting)

---

## 1. Non-Verbal Cues Display 🎭

### Problem Solved
Students reported that non-verbal cues weren't displaying, making it difficult to learn behavioral observation skills.

### What's New in the API Response

Every patient response now includes rich non-verbal data:

```typescript
interface PatientMessageResponse {
  patient_response: string;           // Clean dialogue text (no parentheses)
  clinical_signals: ClinicalSignal[];
  emotional_state: string;            // e.g., "anxious_but_cooperative"
  rapport_level: number;              // 1-10
  
  // 🆕 NEW - Rich Non-Verbal Data
  non_verbal_cues: string[];          // e.g., ["avoids eye contact", "voice trembles"]
  somatic_sensations: string[];       // e.g., ["chest tightness", "stomach churns"]
  behavioral_observations: string[];  // e.g., ["Eye Contact: avoids eye contact", "Posture: slouched"]
  
  success: boolean;
  message: string;
}
```

### Example API Response

```json
{
  "patient_response": "I just... I don't know if I can talk about it",
  "non_verbal_cues": [
    "avoids eye contact",
    "voice trembles slightly",
    "fidgets with hands"
  ],
  "somatic_sensations": [
    "chest tightness",
    "stomach churns"
  ],
  "behavioral_observations": [
    "Eye Contact: avoids eye contact",
    "Vocal Quality: voice trembles slightly",
    "Hand Movement: fidgets with hands nervously"
  ],
  "emotional_state": "anxious_guarded",
  "rapport_level": 4,
  "clinical_signals": [...],
  "success": true,
  "message": "Response generated successfully"
}
```

### Frontend Implementation

#### Component Structure

```typescript
// components/PatientResponse.tsx

import React, { useState } from 'react';
import { ChevronDown, ChevronUp, Eye, Heart, User } from 'lucide-react';

interface PatientResponseProps {
  response: PatientMessageResponse;
  isLatest?: boolean;
}

export function PatientResponse({ response, isLatest = false }: PatientResponseProps) {
  const [showObservations, setShowObservations] = useState(isLatest);

  const totalObservations = 
    (response.behavioral_observations?.length || 0) +
    (response.somatic_sensations?.length || 0) +
    (response.non_verbal_cues?.length || 0);

  return (
    <div className="patient-response-container">
      {/* Main Message */}
      <div className="patient-dialogue">
        <div className="patient-avatar">
          <img src="/avatars/patient.png" alt="Patient" />
          <EmotionalStateIndicator state={response.emotional_state} />
        </div>
        
        <div className="message-content">
          <div className="message-bubble">
            <p className="patient-text">{response.patient_response}</p>
          </div>
          
          {/* Clinical Observations Toggle */}
          {totalObservations > 0 && (
            <button 
              className="observations-toggle"
              onClick={() => setShowObservations(!showObservations)}
              aria-expanded={showObservations}
            >
              <Eye size={16} />
              <span>Clinical Observations ({totalObservations})</span>
              {showObservations ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
            </button>
          )}
        </div>
      </div>

      {/* Expandable Observations Panel */}
      {showObservations && totalObservations > 0 && (
        <div className="observations-panel">
          {/* Behavioral Observations */}
          {response.behavioral_observations?.length > 0 && (
            <ObservationCategory
              title="Behavioral Observations"
              icon={<User size={18} />}
              color="blue"
            >
              {response.behavioral_observations.map((obs, i) => {
                const [category, detail] = obs.split(': ');
                return (
                  <ObservationItem key={i}>
                    <span className="observation-category">{category}:</span>
                    <span className="observation-detail">{detail}</span>
                  </ObservationItem>
                );
              })}
            </ObservationCategory>
          )}

          {/* Somatic Sensations */}
          {response.somatic_sensations?.length > 0 && (
            <ObservationCategory
              title="Somatic Sensations"
              icon={<Heart size={18} />}
              color="amber"
            >
              {response.somatic_sensations.map((sensation, i) => (
                <SomaticItem key={i}>{sensation}</SomaticItem>
              ))}
            </ObservationCategory>
          )}

          {/* Additional Non-Verbal Cues */}
          {response.non_verbal_cues?.length > 0 && (
            <ObservationCategory
              title="Other Cues"
              icon={<Eye size={18} />}
              color="purple"
            >
              <div className="cues-tags">
                {response.non_verbal_cues.map((cue, i) => (
                  <span key={i} className="cue-tag">{cue}</span>
                ))}
              </div>
            </ObservationCategory>
          )}
        </div>
      )}

      {/* Patient State Footer */}
      <div className="patient-state-footer">
        <RapportMeter level={response.rapport_level} />
        <EmotionalStateLabel state={response.emotional_state} />
      </div>
    </div>
  );
}

// Helper Components
function ObservationCategory({ title, icon, color, children }) {
  return (
    <div className={`observation-category category-${color}`}>
      <h4 className="category-title">
        {icon}
        <span>{title}</span>
      </h4>
      <div className="category-content">
        {children}
      </div>
    </div>
  );
}

function ObservationItem({ children }) {
  return <div className="observation-item">{children}</div>;
}

function SomaticItem({ children }) {
  return <div className="somatic-item">{children}</div>;
}

function EmotionalStateIndicator({ state }) {
  const stateConfig = {
    'anxious_but_cooperative': { emoji: '😰', color: '#f59e0b' },
    'withdrawn_and_low_energy': { emoji: '😔', color: '#6b7280' },
    'guarded_and_hypervigilant': { emoji: '😬', color: '#ef4444' },
    'more_relaxed_and_trusting': { emoji: '😌', color: '#10b981' },
    'opening_up_more': { emoji: '🙂', color: '#3b82f6' },
    'becoming_more_guarded': { emoji: '😐', color: '#f59e0b' },
  };

  const config = stateConfig[state] || { emoji: '😐', color: '#6b7280' };

  return (
    <div 
      className="emotional-state-indicator"
      style={{ backgroundColor: config.color }}
      title={state}
    >
      <span className="state-emoji">{config.emoji}</span>
    </div>
  );
}

function EmotionalStateLabel({ state }) {
  return (
    <div className="emotional-state-label">
      <span className="label-text">État émotionnel:</span>
      <span className="state-value">{state.replace(/_/g, ' ')}</span>
    </div>
  );
}

function RapportMeter({ level }) {
  const getColor = (level: number) => {
    if (level >= 7) return '#10b981'; // green
    if (level >= 4) return '#fbbf24'; // yellow
    return '#ef4444'; // red
  };

  return (
    <div className="rapport-meter">
      <span className="rapport-label">Rapport: {level}/10</span>
      <div className="rapport-bar">
        <div 
          className="rapport-fill"
          style={{ 
            width: `${level * 10}%`,
            backgroundColor: getColor(level)
          }}
        />
      </div>
    </div>
  );
}
```

#### Styling (CSS/Tailwind)

```css
/* components/PatientResponse.css */

.patient-response-container {
  margin-bottom: 1.5rem;
}

.patient-dialogue {
  display: flex;
  gap: 1rem;
  align-items: flex-start;
}

.patient-avatar {
  position: relative;
  flex-shrink: 0;
}

.patient-avatar img {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  border: 2px solid #e5e7eb;
}

.emotional-state-indicator {
  position: absolute;
  bottom: -4px;
  right: -4px;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 2px solid white;
  box-shadow: 0 2px 4px rgba(0, 0, 0, 0.1);
}

.state-emoji {
  font-size: 14px;
}

.message-content {
  flex: 1;
  min-width: 0;
}

.message-bubble {
  background: #f3f4f6;
  border-radius: 1rem;
  padding: 1rem 1.25rem;
  margin-bottom: 0.5rem;
}

.patient-text {
  color: #1f2937;
  line-height: 1.6;
  margin: 0;
}

.observations-toggle {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 1rem;
  background: white;
  border: 1px solid #e5e7eb;
  border-radius: 0.5rem;
  color: #6b7280;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.2s;
}

.observations-toggle:hover {
  background: #f9fafb;
  border-color: #d1d5db;
}

.observations-panel {
  margin-top: 1rem;
  padding: 1.5rem;
  background: #fafafa;
  border-radius: 0.75rem;
  border-left: 4px solid #3b82f6;
}

.observation-category {
  margin-bottom: 1.5rem;
}

.observation-category:last-child {
  margin-bottom: 0;
}

.category-title {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.875rem;
  font-weight: 600;
  color: #374151;
  margin-bottom: 0.75rem;
}

.category-blue .category-title { color: #3b82f6; }
.category-amber .category-title { color: #f59e0b; }
.category-purple .category-title { color: #8b5cf6; }

.category-content {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.observation-item {
  display: flex;
  gap: 0.5rem;
  padding: 0.75rem;
  background: white;
  border-radius: 0.5rem;
  box-shadow: 0 1px 2px rgba(0, 0, 0, 0.05);
}

.observation-category {
  font-weight: 600;
  color: #6366f1;
  flex-shrink: 0;
}

.observation-detail {
  color: #4b5563;
}

.somatic-item {
  padding: 0.75rem;
  background: white;
  border-radius: 0.5rem;
  border-left: 3px solid #f59e0b;
  color: #78350f;
  font-weight: 500;
}

.cues-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.cue-tag {
  padding: 0.375rem 0.875rem;
  background: white;
  border: 1px solid #e5e7eb;
  border-radius: 9999px;
  font-size: 0.8125rem;
  color: #6b7280;
}

.patient-state-footer {
  display: flex;
  align-items: center;
  gap: 1.5rem;
  margin-top: 0.75rem;
  padding: 0.75rem 1rem;
  background: white;
  border-radius: 0.5rem;
  border: 1px solid #e5e7eb;
}

.rapport-meter {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex: 1;
}

.rapport-label {
  font-size: 0.75rem;
  font-weight: 600;
  color: #6b7280;
  min-width: 80px;
}

.rapport-bar {
  flex: 1;
  height: 8px;
  background: #e5e7eb;
  border-radius: 9999px;
  overflow: hidden;
}

.rapport-fill {
  height: 100%;
  transition: width 0.3s, background-color 0.3s;
  border-radius: 9999px;
}

.emotional-state-label {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.75rem;
}

.label-text {
  color: #9ca3af;
  font-weight: 500;
}

.state-value {
  color: #4b5563;
  font-weight: 600;
  text-transform: capitalize;
}

/* Responsive */
@media (max-width: 640px) {
  .patient-dialogue {
    flex-direction: column;
  }
  
  .patient-state-footer {
    flex-direction: column;
    align-items: stretch;
    gap: 1rem;
  }
  
  .rapport-meter {
    flex-direction: column;
    align-items: stretch;
  }
}
```

---

## 2. Student Progress Dashboard 📊

### Overview
Display comprehensive student progress across all sessions in an internship.

### API Endpoint

```typescript
GET /api/internship/memory/{internship_id}/{user_id}

Response Interface:
{
  found: boolean;
  memory?: {
    internship_id: string;
    user_id: string;
    created_at: string;
    last_session_at: string;
    total_sessions: number;
    current_session_number: number;
    
    sessions: Array<{
      session_number: number;
      session_type: string;
      duration_minutes: number;
      key_activities: string[];
      outcomes: string;
      student_skills_demonstrated: string[];
      feedback_highlights: string;
    }>;
    
    patient_memory: {
      techniques_learned: string[];              // ["safe_place", "container"]
      safe_place_details: string | null;         // "A quiet beach at sunset..."
      resource_installation: object;
      trauma_targets: Array<{
        description: string;
        sud: number;
        emotion: string;
        added_at: string;
      }>;
      processing_history: any[];
      current_sud_baseline: number | null;
      bilateral_stimulation_preferences: string | null;
    };
    
    student_progress: {
      skills_demonstrated: Record<string, number>;  // {"empathy": 5, "active_listening": 8}
      areas_of_strength: string[];
      areas_for_improvement: string[];
      supervisor_notes: Array<{
        note: string;
        session_number: number;
        timestamp: string;
      }>;
      improvement_trends: object;
    };
    
    conversation_memory: {
      key_moments: any[];
      established_rapport_notes: string[];
      patient_preferences: object;
    };
  };
}
```

### Full Dashboard Component

```typescript
// pages/ProgressDashboard.tsx

import React, { useEffect, useState } from 'react';
import { 
  CheckCircle, 
  TrendingUp, 
  Award, 
  Target,
  Calendar,
  BookOpen,
  Heart,
  Brain
} from 'lucide-react';

interface ProgressDashboardProps {
  internshipId: string;
  userId: string;
}

export function ProgressDashboard({ internshipId, userId }: ProgressDashboardProps) {
  const [memory, setMemory] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function loadMemory() {
      try {
        const response = await fetch(
          `/api/internship/memory/${internshipId}/${userId}`
        );
        
        if (!response.ok) {
          throw new Error('Failed to load progress data');
        }
        
        const data = await response.json();
        
        if (data.found) {
          setMemory(data.memory);
        } else {
          setError('No progress data found for this internship');
        }
      } catch (err) {
        setError(err.message);
      } finally {
        setLoading(false);
      }
    }
    
    loadMemory();
  }, [internshipId, userId]);

  if (loading) {
    return (
      <div className="dashboard-loading">
        <div className="spinner" />
        <p>Loading your progress...</p>
      </div>
    );
  }

  if (error || !memory) {
    return (
      <div className="dashboard-error">
        <div className="error-icon">⚠️</div>
        <h3>No Progress Data Available</h3>
        <p>{error || 'Start a session to begin tracking your progress.'}</p>
      </div>
    );
  }

  return (
    <div className="progress-dashboard">
      {/* Header */}
      <div className="dashboard-header">
        <div>
          <h1>Your Learning Progress</h1>
          <p className="subtitle">
            Track your skills and techniques across all sessions
          </p>
        </div>
      </div>

      {/* Stats Overview */}
      <div className="stats-grid">
        <StatCard
          icon={<Calendar className="stat-icon" />}
          label="Sessions Completed"
          value={memory.total_sessions}
          color="blue"
          trend={memory.total_sessions > 0 ? 'up' : null}
        />
        <StatCard
          icon={<Award className="stat-icon" />}
          label="Techniques Mastered"
          value={memory.patient_memory.techniques_learned.length}
          color="green"
        />
        <StatCard
          icon={<TrendingUp className="stat-icon" />}
          label="Skills Demonstrated"
          value={Object.keys(memory.student_progress.skills_demonstrated).length}
          color="purple"
        />
        <StatCard
          icon={<Heart className="stat-icon" />}
          label="Current Rapport"
          value={memory.patient_memory.current_sud_baseline ? 
            `SUD ${memory.patient_memory.current_sud_baseline}/10` : 
            'N/A'}
          color="pink"
        />
      </div>

      {/* Main Content Grid */}
      <div className="dashboard-grid">
        {/* Left Column */}
        <div className="dashboard-column">
          {/* Techniques Learned */}
          {memory.patient_memory.techniques_learned.length > 0 && (
            <DashboardCard title="🎯 Techniques Mastered">
              <TechniquesGrid techniques={memory.patient_memory.techniques_learned} />
            </DashboardCard>
          )}

          {/* Safe Place */}
          {memory.patient_memory.safe_place_details && (
            <DashboardCard title="🏝️ Safe Place Established">
              <SafePlaceDisplay details={memory.patient_memory.safe_place_details} />
            </DashboardCard>
          )}

          {/* Trauma Targets */}
          {memory.patient_memory.trauma_targets?.length > 0 && (
            <DashboardCard title="🎯 Trauma Targets Identified">
              <TraumaTargetsList targets={memory.patient_memory.trauma_targets} />
            </DashboardCard>
          )}
        </div>

        {/* Right Column */}
        <div className="dashboard-column">
          {/* Skills Chart */}
          <DashboardCard title="💪 Skills Demonstrated">
            <SkillsChart skills={memory.student_progress.skills_demonstrated} />
          </DashboardCard>

          {/* Strengths & Improvements */}
          <div className="split-card-grid">
            <DashboardCard title="⭐ Strengths" size="half">
              <StrengthsList items={memory.student_progress.areas_of_strength} />
            </DashboardCard>
            
            <DashboardCard title="🎯 Areas to Improve" size="half">
              <ImprovementsList items={memory.student_progress.areas_for_improvement} />
            </DashboardCard>
          </div>

          {/* Recent Sessions */}
          {memory.sessions.length > 0 && (
            <DashboardCard title="📚 Recent Sessions">
              <SessionsTimeline sessions={memory.sessions.slice(-3)} />
            </DashboardCard>
          )}
        </div>
      </div>
    </div>
  );
}

// Sub-components
function StatCard({ icon, label, value, color, trend }) {
  return (
    <div className={`stat-card stat-${color}`}>
      <div className="stat-icon-wrapper">{icon}</div>
      <div className="stat-content">
        <div className="stat-value">{value}</div>
        <div className="stat-label">{label}</div>
      </div>
      {trend && (
        <div className={`stat-trend trend-${trend}`}>
          <TrendingUp size={16} />
        </div>
      )}
    </div>
  );
}

function DashboardCard({ title, children, size = 'full' }) {
  return (
    <div className={`dashboard-card card-${size}`}>
      <h3 className="card-title">{title}</h3>
      <div className="card-content">{children}</div>
    </div>
  );
}

function TechniquesGrid({ techniques }) {
  const techniqueInfo = {
    'safe_place': { icon: '🏝️', label: 'Safe Place', color: 'blue' },
    'container': { icon: '📦', label: 'Container Technique', color: 'green' },
    'resource_installation': { icon: '💎', label: 'Resource Installation', color: 'purple' },
    'bilateral_stimulation': { icon: '👁️', label: 'Bilateral Stimulation', color: 'pink' },
  };

  return (
    <div className="techniques-grid">
      {techniques.map(tech => {
        const info = techniqueInfo[tech] || { icon: '✓', label: tech, color: 'gray' };
        return (
          <div key={tech} className={`technique-card technique-${info.color}`}>
            <div className="technique-icon">{info.icon}</div>
            <div className="technique-label">{info.label}</div>
            <CheckCircle className="technique-check" size={16} />
          </div>
        );
      })}
    </div>
  );
}

function SafePlaceDisplay({ details }) {
  return (
    <div className="safe-place-card">
      <p className="safe-place-text">{details}</p>
      <div className="safe-place-badge">
        <CheckCircle size={14} />
        <span>Established and remembered by patient</span>
      </div>
    </div>
  );
}

function TraumaTargetsList({ targets }) {
  return (
    <div className="trauma-targets-list">
      {targets.map((target, i) => (
        <div key={i} className="target-item">
          <div className="target-description">{target.description}</div>
          <div className="target-meta">
            <span className="target-emotion">{target.emotion}</span>
            <span className="target-sud">SUD: {target.sud}/10</span>
          </div>
        </div>
      ))}
    </div>
  );
}

function SkillsChart({ skills }) {
  const sortedSkills = Object.entries(skills)
    .sort(([,a], [,b]) => b - a)
    .slice(0, 10);
  
  const maxCount = Math.max(...sortedSkills.map(([,count]) => count));

  return (
    <div className="skills-chart">
      {sortedSkills.map(([skill, count]) => (
        <SkillBar 
          key={skill}
          skill={skill}
          count={count}
          percentage={(count / maxCount) * 100}
        />
      ))}
    </div>
  );
}

function SkillBar({ skill, count, percentage }) {
  return (
    <div className="skill-bar-container">
      <div className="skill-info">
        <span className="skill-name">{skill.replace(/_/g, ' ')}</span>
        <span className="skill-count">{count}×</span>
      </div>
      <div className="skill-bar-track">
        <div 
          className="skill-bar-fill"
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  );
}

function StrengthsList({ items }) {
  if (!items || items.length === 0) {
    return <p className="empty-message">Complete sessions to identify strengths</p>;
  }

  return (
    <ul className="items-list">
      {items.map((item, i) => (
        <li key={i} className="strength-item">
          <CheckCircle size={16} className="item-icon icon-green" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

function ImprovementsList({ items }) {
  if (!items || items.length === 0) {
    return <p className="empty-message">No specific areas identified yet</p>;
  }

  return (
    <ul className="items-list">
      {items.map((item, i) => (
        <li key={i} className="improvement-item">
          <Target size={16} className="item-icon icon-blue" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}

function SessionsTimeline({ sessions }) {
  return (
    <div className="sessions-timeline">
      {sessions.map(session => (
        <div key={session.session_number} className="timeline-item">
          <div className="timeline-marker">{session.session_number}</div>
          <div className="timeline-content">
            <div className="timeline-header">
              <span className="session-type">{session.session_type}</span>
              <span className="session-duration">{session.duration_minutes} min</span>
            </div>
            {session.key_activities.length > 0 && (
              <div className="session-activities">
                {session.key_activities.map((activity, i) => (
                  <span key={i} className="activity-tag">
                    {activity.replace(/_/g, ' ')}
                  </span>
                ))}
              </div>
            )}
            {session.outcomes && (
              <p className="session-outcomes">{session.outcomes}</p>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
```

### Dashboard Styling

```css
/* pages/ProgressDashboard.css */

.progress-dashboard {
  max-width: 1400px;
  margin: 0 auto;
  padding: 2rem;
}

.dashboard-header {
  margin-bottom: 2rem;
}

.dashboard-header h1 {
  font-size: 2.5rem;
  font-weight: 700;
  color: #111827;
  margin-bottom: 0.5rem;
}

.subtitle {
  color: #6b7280;
  font-size: 1.125rem;
}

/* Stats Grid */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 1.5rem;
  margin-bottom: 2.5rem;
}

.stat-card {
  position: relative;
  padding: 1.75rem;
  border-radius: 1rem;
  display: flex;
  align-items: center;
  gap: 1.25rem;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
  transition: transform 0.2s, box-shadow 0.2s;
  overflow: hidden;
}

.stat-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
}

.stat-card.stat-blue { background: linear-gradient(135deg, #dbeafe 0%, #bfdbfe 100%); }
.stat-card.stat-green { background: linear-gradient(135deg, #d1fae5 0%, #a7f3d0 100%); }
.stat-card.stat-purple { background: linear-gradient(135deg, #e9d5ff 0%, #d8b4fe 100%); }
.stat-card.stat-pink { background: linear-gradient(135deg, #fce7f3 0%, #fbcfe8 100%); }

.stat-icon-wrapper {
  width: 56px;
  height: 56px;
  background: rgba(255, 255, 255, 0.9);
  border-radius: 0.75rem;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #374151;
}

.stat-content {
  flex: 1;
}

.stat-value {
  font-size: 2.25rem;
  font-weight: 700;
  color: #111827;
  line-height: 1;
  margin-bottom: 0.25rem;
}

.stat-label {
  font-size: 0.875rem;
  color: #6b7280;
  font-weight: 500;
}

.stat-trend {
  position: absolute;
  top: 1rem;
  right: 1rem;
  opacity: 0.6;
}

/* Dashboard Grid */
.dashboard-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(500px, 1fr));
  gap: 2rem;
}

.dashboard-column {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.dashboard-card {
  background: white;
  border-radius: 1rem;
  padding: 1.75rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.1);
}

.card-title {
  font-size: 1.25rem;
  font-weight: 600;
  color: #111827;
  margin-bottom: 1.25rem;
}

.split-card-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.5rem;
}

/* Techniques Grid */
.techniques-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 1rem;
}

.technique-card {
  position: relative;
  padding: 1.25rem;
  border: 2px solid #e5e7eb;
  border-radius: 0.75rem;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.75rem;
  transition: all 0.2s;
  cursor: pointer;
}

.technique-card:hover {
  border-color: #3b82f6;
  box-shadow: 0 4px 12px rgba(59, 130, 246, 0.15);
  transform: translateY(-2px);
}

.technique-icon {
  font-size: 2rem;
}

.technique-label {
  font-size: 0.875rem;
  font-weight: 600;
  text-align: center;
  color: #374151;
}

.technique-check {
  position: absolute;
  top: 0.5rem;
  right: 0.5rem;
  color: #10b981;
}

/* Safe Place Card */
.safe-place-card {
  padding: 1.5rem;
  background: linear-gradient(135deg, #fef3c7 0%, #fde68a 100%);
  border-radius: 0.75rem;
  border-left: 4px solid #f59e0b;
}

.safe-place-text {
  font-size: 1.125rem;
  color: #78350f;
  margin-bottom: 1rem;
  font-style: italic;
  line-height: 1.6;
}

.safe-place-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.5rem 1rem;
  background: white;
  border-radius: 9999px;
  font-size: 0.8125rem;
  font-weight: 600;
  color: #10b981;
}

/* Trauma Targets List */
.trauma-targets-list {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.target-item {
  padding: 1.25rem;
  background: #f9fafb;
  border-radius: 0.75rem;
  border-left: 4px solid #ef4444;
}

.target-description {
  font-weight: 500;
  color: #111827;
  margin-bottom: 0.75rem;
}

.target-meta {
  display: flex;
  gap: 1rem;
}

.target-emotion {
  padding: 0.25rem 0.75rem;
  background: #fee2e2;
  color: #991b1b;
  border-radius: 9999px;
  font-size: 0.75rem;
  font-weight: 600;
}

.target-sud {
  padding: 0.25rem 0.75rem;
  background: #dbeafe;
  color: #1e40af;
  border-radius: 9999px;
  font-size: 0.75rem;
  font-weight: 600;
}

/* Skills Chart */
.skills-chart {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}

.skill-bar-container {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.skill-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.skill-name {
  font-weight: 500;
  color: #374151;
  text-transform: capitalize;
}

.skill-count {
  font-size: 0.875rem;
  font-weight: 600;
  color: #6b7280;
}

.skill-bar-track {
  height: 10px;
  background: #e5e7eb;
  border-radius: 9999px;
  overflow: hidden;
}

.skill-bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #3b82f6 0%, #8b5cf6 100%);
  border-radius: 9999px;
  transition: width 0.4s ease-out;
}

/* Lists */
.items-list {
  list-style: none;
  padding: 0;
  margin: 0;
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.strength-item,
.improvement-item {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
  padding: 0.875rem;
  background: #f9fafb;
  border-radius: 0.5rem;
}

.item-icon {
  flex-shrink: 0;
  margin-top: 0.125rem;
}

.icon-green { color: #10b981; }
.icon-blue { color: #3b82f6; }

.empty-message {
  color: #9ca3af;
  font-style: italic;
  text-align: center;
  padding: 1rem;
}

/* Sessions Timeline */
.sessions-timeline {
  display: flex;
  flex-direction: column;
  gap: 1.5rem;
}

.timeline-item {
  display: flex;
  gap: 1rem;
}

.timeline-marker {
  flex-shrink: 0;
  width: 40px;
  height: 40px;
  background: linear-gradient(135deg, #3b82f6 0%, #8b5cf6 100%);
  color: white;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 1rem;
}

.timeline-content {
  flex: 1;
  padding-bottom: 1.5rem;
  border-bottom: 1px solid #e5e7eb;
}

.timeline-item:last-child .timeline-content {
  border-bottom: none;
  padding-bottom: 0;
}

.timeline-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.75rem;
}

.session-type {
  font-weight: 600;
  color: #111827;
  text-transform: capitalize;
}

.session-duration {
  font-size: 0.875rem;
  color: #6b7280;
}

.session-activities {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-bottom: 0.75rem;
}

.activity-tag {
  padding: 0.25rem 0.75rem;
  background: #ede9fe;
  color: #6b21a8;
  border-radius: 9999px;
  font-size: 0.75rem;
  font-weight: 500;
  text-transform: capitalize;
}

.session-outcomes {
  color: #6b7280;
  font-size: 0.875rem;
  line-height: 1.6;
  margin: 0;
}

/* Loading & Error States */
.dashboard-loading,
.dashboard-error {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  gap: 1rem;
}

.spinner {
  width: 48px;
  height: 48px;
  border: 4px solid #e5e7eb;
  border-top-color: #3b82f6;
  border-radius: 50%;
  animation: spin 1s linear infinite;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.error-icon {
  font-size: 4rem;
}

.dashboard-error h3 {
  color: #111827;
  margin: 0;
}

.dashboard-error p {
  color: #6b7280;
  margin: 0;
}

/* Responsive */
@media (max-width: 1024px) {
  .dashboard-grid {
    grid-template-columns: 1fr;
  }
  
  .split-card-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .stats-grid {
    grid-template-columns: 1fr;
  }
  
  .techniques-grid {
    grid-template-columns: 1fr;
  }
}
```

---

## 3. Session Continuity Indicator 🔗

### Purpose
Show students when they're continuing from previous sessions and what the patient remembers.

### Component

```typescript
// components/SessionContinuityBanner.tsx

import { Link, Clock, CheckCircle } from 'lucide-react';

interface SessionContinuityBannerProps {
  hasPreviousSessions: boolean;
  sessionNumber: number;
  techniquesLearned: string[];
  lastSessionDate?: string;
}

export function SessionContinuityBanner({
  hasPreviousSessions,
  sessionNumber,
  techniquesLearned,
  lastSessionDate
}: SessionContinuityBannerProps) {
  if (!hasPreviousSessions) {
    return (
      <div className="continuity-banner banner-new">
        <div className="banner-icon">🆕</div>
        <div className="banner-content">
          <h4>Welcome to Your First Session</h4>
          <p>Begin your internship journey. The patient has no prior knowledge of you.</p>
        </div>
      </div>
    );
  }

  const formatDate = (dateString: string) => {
    const date = new Date(dateString);
    return date.toLocaleDateString('en-US', { 
      month: 'short', 
      day: 'numeric',
      year: 'numeric'
    });
  };

  return (
    <div className="continuity-banner banner-continuing">
      <div className="banner-icon">🔗</div>
      <div className="banner-content">
        <h4>
          <Link size={18} />
          Session {sessionNumber} - Continuing Internship
        </h4>
        <p className="banner-description">
          The patient <strong>remembers everything</strong> from your{' '}
          {sessionNumber - 1} previous session{sessionNumber > 2 ? 's' : ''}.
          {lastSessionDate && (
            <span className="last-session-date">
              <Clock size={14} />
              Last session: {formatDate(lastSessionDate)}
            </span>
          )}
        </p>
        
        {techniquesLearned.length > 0 && (
          <div className="techniques-remembered">
            <div className="techniques-header">
              <CheckCircle size={16} />
              <span>Techniques Established:</span>
            </div>
            <div className="techniques-tags">
              {techniquesLearned.map(tech => (
                <TechniqueTag key={tech} technique={tech} />
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function TechniqueTag({ technique }: { technique: string }) {
  const displayNames = {
    'safe_place': '🏝️ Safe Place',
    'container': '📦 Container',
    'resource_installation': '💎 Resources',
    'bilateral_stimulation': '👁️ BLS Training',
  };

  return (
    <span className="technique-tag">
      {displayNames[technique] || technique}
    </span>
  );
}
```

### Usage in Session Page

```typescript
// pages/InternshipSession.tsx

function InternshipSession() {
  const [sessionInfo, setSessionInfo] = useState(null);

  useEffect(() => {
    async function initializeSession() {
      // Get memory first
      const memoryResponse = await fetch(
        `/api/internship/memory/${internshipId}/${userId}`
      );
      const memoryData = await memoryResponse.json();

      // Then initialize session
      const sessionResponse = await fetch('/api/internship/patient/initialize', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          case_id: caseId,
          patient_profile: patientProfile,
          scenario_config: scenarioConfig,
          internship_id: internshipId,
          user_id: userId,
        })
      });

      const sessionData = await sessionResponse.json();

      setSessionInfo({
        sessionId: sessionData.session_id,
        hasPreviousSessions: memoryData.found,
        sessionNumber: memoryData.found ? 
          memoryData.memory.current_session_number + 1 : 1,
        techniquesLearned: memoryData.found ? 
          memoryData.memory.patient_memory.techniques_learned : [],
        lastSessionDate: memoryData.found ? 
          memoryData.memory.last_session_at : null,
      });
    }

    initializeSession();
  }, []);

  return (
    <div className="session-page">
      {sessionInfo && (
        <SessionContinuityBanner
          hasPreviousSessions={sessionInfo.hasPreviousSessions}
          sessionNumber={sessionInfo.sessionNumber}
          techniquesLearned={sessionInfo.techniquesLearned}
          lastSessionDate={sessionInfo.lastSessionDate}
        />
      )}
      
      {/* Rest of session interface */}
    </div>
  );
}
```

### Styling

```css
/* components/SessionContinuityBanner.css */

.continuity-banner {
  display: flex;
  gap: 1.25rem;
  padding: 1.5rem;
  border-radius: 0.75rem;
  margin-bottom: 2rem;
  box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
}

.banner-new {
  background: linear-gradient(135deg, #dbeafe 0%, #bfdbfe 100%);
  border-left: 4px solid #3b82f6;
}

.banner-continuing {
  background: linear-gradient(135deg, #d1fae5 0%, #a7f3d0 100%);
  border-left: 4px solid #10b981;
}

.banner-icon {
  font-size: 2.5rem;
  flex-shrink: 0;
}

.banner-content {
  flex: 1;
}

.banner-content h4 {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 1.125rem;
  font-weight: 600;
  color: #111827;
  margin: 0 0 0.5rem 0;
}

.banner-description {
  color: #374151;
  line-height: 1.6;
  margin: 0 0 1rem 0;
}

.last-session-date {
  display: inline-flex;
  align-items: center;
  gap: 0.375rem;
  margin-left: 0.5rem;
  padding: 0.25rem 0.75rem;
  background: rgba(255, 255, 255, 0.7);
  border-radius: 9999px;
  font-size: 0.8125rem;
  color: #6b7280;
}

.techniques-remembered {
  padding: 1rem;
  background: rgba(255, 255, 255, 0.7);
  border-radius: 0.5rem;
}

.techniques-header {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-weight: 600;
  color: #059669;
  margin-bottom: 0.75rem;
  font-size: 0.875rem;
}

.techniques-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.technique-tag {
  padding: 0.375rem 0.875rem;
  background: white;
  border: 1px solid rgba(16, 185, 129, 0.3);
  border-radius: 9999px;
  font-size: 0.8125rem;
  font-weight: 500;
  color: #047857;
}
```

---

## 4. Therapist Action Buttons 🤝

### Purpose
Allow students to select non-verbal therapeutic actions (offering tissue, maintaining eye contact, etc.).

### Component

```typescript
// components/TherapistActionSelector.tsx

import { useState } from 'react';
import { Check } from 'lucide-react';

const THERAPIST_ACTIONS = [
  { id: 'tissue', label: 'Offer tissue', icon: '🧻', category: 'comfort' },
  { id: 'water', label: 'Offer water', icon: '💧', category: 'comfort' },
  { id: 'eye_contact', label: 'Maintain supportive eye contact', icon: '👁️', category: 'presence' },
  { id: 'nod', label: 'Nod empathetically', icon: '👍', category: 'presence' },
  { id: 'lean_forward', label: 'Lean forward (engaged)', icon: '↗️', category: 'presence' },
  { id: 'gentle_touch', label: 'Gentle hand on shoulder', icon: '🤝', category: 'comfort' },
  { id: 'sit_back', label: 'Sit back (give space)', icon: '↙️', category: 'presence' },
];

interface TherapistActionSelectorProps {
  selectedActions: string[];
  onChange: (actions: string[]) => void;
  disabled?: boolean;
}

export function TherapistActionSelector({
  selectedActions,
  onChange,
  disabled = false
}: TherapistActionSelectorProps) {
  const [isExpanded, setIsExpanded] = useState(false);

  const toggleAction = (label: string) => {
    if (disabled) return;
    
    const newActions = selectedActions.includes(label)
      ? selectedActions.filter(a => a !== label)
      : [...selectedActions, label];
    
    onChange(newActions);
  };

  const clearAll = () => {
    onChange([]);
  };

  return (
    <div className="therapist-action-selector">
      <button
        type="button"
        className="actions-toggle"
        onClick={() => setIsExpanded(!isExpanded)}
        disabled={disabled}
      >
        <span className="toggle-icon">🤝</span>
        <span className="toggle-text">
          Non-Verbal Actions
          {selectedActions.length > 0 && (
            <span className="selected-count">({selectedActions.length})</span>
          )}
        </span>
        <span className="toggle-arrow">{isExpanded ? '▲' : '▼'}</span>
      </button>

      {isExpanded && (
        <div className="actions-panel">
          <p className="actions-hint">
            Optional: Select non-verbal actions to accompany your message
          </p>
          
          <div className="actions-grid">
            {THERAPIST_ACTIONS.map(action => (
              <ActionButton
                key={action.id}
                action={action}
                isSelected={selectedActions.includes(action.label)}
                onToggle={() => toggleAction(action.label)}
                disabled={disabled}
              />
            ))}
          </div>

          {selectedActions.length > 0 && (
            <div className="actions-footer">
              <div className="selected-actions">
                {selectedActions.map(action => (
                  <span key={action} className="selected-tag">
                    {action}
                    <button
                      type="button"
                      className="remove-action"
                      onClick={() => toggleAction(action)}
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
              <button
                type="button"
                className="clear-all-btn"
                onClick={clearAll}
              >
                Clear All
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ActionButton({ action, isSelected, onToggle, disabled }) {
  return (
    <button
      type="button"
      className={`action-btn ${isSelected ? 'selected' : ''} category-${action.category}`}
      onClick={onToggle}
      disabled={disabled}
    >
      <span className="action-icon">{action.icon}</span>
      <span className="action-label">{action.label}</span>
      {isSelected && (
        <Check className="action-check" size={16} />
      )}
    </button>
  );
}
```

### Integration in Chat Component

```typescript
// components/ChatInterface.tsx

function ChatInterface() {
  const [message, setMessage] = useState('');
  const [therapistActions, setTherapistActions] = useState<string[]>([]);
  const [isSending, setIsSending] = useState(false);

  const handleSend = async () => {
    if (!message.trim() || isSending) return;

    setIsSending(true);

    try {
      const response = await fetch('/api/internship/patient/message', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sessionId,
          student_message: message,
          context: {
            message_number: messageCount,
            elapsed_time_minutes: calculateElapsedTime()
          },
          therapist_actions: therapistActions  // Include selected actions
        })
      });

      const data = await response.json();
      
      // Add to conversation
      addMessage('student', message, therapistActions);
      addMessage('patient', data.patient_response, null, data);

      // Clear inputs
      setMessage('');
      setTherapistActions([]);
    } catch (error) {
      console.error('Failed to send message:', error);
    } finally {
      setIsSending(false);
    }
  };

  return (
    <div className="chat-interface">
      {/* Messages Display */}
      <div className="messages-container">
        {messages.map((msg, i) => (
          <MessageBubble key={i} message={msg} />
        ))}
      </div>

      {/* Input Area */}
      <div className="input-area">
        {/* Therapist Actions Selector */}
        <TherapistActionSelector
          selectedActions={therapistActions}
          onChange={setTherapistActions}
          disabled={isSending}
        />

        {/* Text Input */}
        <div className="message-input-container">
          <textarea
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                handleSend();
              }
            }}
            placeholder="Type your response to the patient..."
            disabled={isSending}
            rows={3}
          />
          <button
            onClick={handleSend}
            disabled={!message.trim() || isSending}
            className="send-btn"
          >
            {isSending ? 'Sending...' : 'Send'}
          </button>
        </div>
      </div>
    </div>
  );
}
```

### Styling

```css
/* components/TherapistActionSelector.css */

.therapist-action-selector {
  margin-bottom: 1rem;
}

.actions-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.875rem 1.25rem;
  background: #f9fafb;
  border: 1px solid #e5e7eb;
  border-radius: 0.5rem;
  cursor: pointer;
  transition: all 0.2s;
  font-size: 0.9375rem;
  font-weight: 500;
  color: #374151;
}

.actions-toggle:hover:not(:disabled) {
  background: #f3f4f6;
  border-color: #d1d5db;
}

.actions-toggle:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.toggle-icon {
  font-size: 1.25rem;
}

.toggle-text {
  flex: 1;
  text-align: left;
}

.selected-count {
  margin-left: 0.5rem;
  padding: 0.125rem 0.5rem;
  background: #3b82f6;
  color: white;
  border-radius: 9999px;
  font-size: 0.75rem;
  font-weight: 600;
}

.toggle-arrow {
  color: #9ca3af;
}

.actions-panel {
  margin-top: 0.75rem;
  padding: 1.25rem;
  background: white;
  border: 1px solid #e5e7eb;
  border-radius: 0.75rem;
}

.actions-hint {
  color: #6b7280;
  font-size: 0.875rem;
  margin: 0 0 1rem 0;
}

.actions-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 0.75rem;
  margin-bottom: 1rem;
}

.action-btn {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.5rem;
  padding: 1rem;
  background: #f9fafb;
  border: 2px solid #e5e7eb;
  border-radius: 0.5rem;
  cursor: pointer;
  transition: all 0.2s;
}

.action-btn:hover:not(:disabled) {
  background: #f3f4f6;
  border-color: #d1d5db;
  transform: translateY(-2px);
}

.action-btn.selected {
  background: #eff6ff;
  border-color: #3b82f6;
}

.action-btn.category-comfort.selected {
  background: #fef3c7;
  border-color: #f59e0b;
}

.action-btn:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.action-icon {
  font-size: 1.75rem;
}

.action-label {
  font-size: 0.8125rem;
  font-weight: 500;
  text-align: center;
  color: #374151;
}

.action-check {
  position: absolute;
  top: 0.5rem;
  right: 0.5rem;
  color: #3b82f6;
}

.actions-footer {
  display: flex;
  align-items: center;
  gap: 1rem;
  padding-top: 1rem;
  border-top: 1px solid #e5e7eb;
}

.selected-actions {
  flex: 1;
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
}

.selected-tag {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.375rem 0.75rem;
  background: #eff6ff;
  border: 1px solid #3b82f6;
  border-radius: 9999px;
  font-size: 0.8125rem;
  color: #1e40af;
}

.remove-action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  background: #3b82f6;
  color: white;
  border: none;
  border-radius: 50%;
  cursor: pointer;
  font-size: 0.75rem;
  line-height: 1;
}

.clear-all-btn {
  padding: 0.5rem 1rem;
  background: white;
  border: 1px solid #e5e7eb;
  border-radius: 0.375rem;
  color: #6b7280;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.2s;
}

.clear-all-btn:hover {
  background: #f9fafb;
  color: #374151;
}
```

---

## 5. API Reference

### Updated Endpoints

#### POST `/api/internship/patient/initialize`

**Request:**
```typescript
{
  case_id: string;
  patient_profile: PatientProfile;
  scenario_config: ScenarioConfig;
  // NEW REQUIRED FIELDS
  internship_id: string;  // Links to persistent memory
  user_id: string;        // Student identifier
}
```

**Response:**
```typescript
{
  session_id: string;
  initial_context: {
    patient_state: string;
    opening_statement: string;
    key_symptoms_to_explore: string[];
    suggested_approach: string;
  };
  // NEW FIELDS
  has_previous_sessions?: boolean;
  previous_techniques_learned?: string[];
  session_number?: number;
  success: boolean;
  message: string;
}
```

#### POST `/api/internship/patient/message`

**Request:**
```typescript
{
  session_id: string;
  student_message: string;
  context: {
    message_number: number;
    elapsed_time_minutes: number;
  };
  // NEW OPTIONAL FIELD
  therapist_actions?: string[];  // e.g., ["offered tissue", "maintained eye contact"]
}
```

**Response:** (See detailed interface in Section 1)

#### GET `/api/internship/memory/{internship_id}/{user_id}`

**Response:** (See detailed interface in Section 2)

#### POST `/api/internship/memory/session-summary`

**Request:**
```typescript
{
  internship_id: string;
  user_id: string;
  session_summary: {
    session_number: number;
    session_type: string;
    duration_minutes: number;
    key_activities: string[];
    outcomes: string;
    student_skills_demonstrated: string[];
    feedback_highlights: string;
  };
}
```

#### POST `/api/internship/memory/update-patient-memory`

**Request:**
```typescript
{
  internship_id: string;
  user_id: string;
  technique_learned?: string;        // e.g., "safe_place"
  safe_place_details?: string;       // e.g., "A quiet beach..."
  trauma_target?: {
    description: string;
    sud: number;
    emotion: string;
  };
  sud_level?: number;
  bls_preference?: string;
}
```

---

## 6. Testing Checklist

### Test 1: Non-Verbal Cues Display ✅

**Steps:**
1. Start a session
2. Send a message to the patient
3. Wait for patient response

**Expected:**
- ✅ Patient response displays in clean text (no parentheses)
- ✅ "Clinical Observations (N)" button appears
- ✅ Clicking button shows/hides observations panel
- ✅ Behavioral observations are categorized
- ✅ Somatic sensations have distinct styling
- ✅ Rapport meter displays (1-10)
- ✅ Emotional state indicator shows correct emoji

**Visual Check:**
- Non-verbal cues are visually distinct
- Panel is easy to expand/collapse
- Colors match design system

---

### Test 2: Progress Dashboard ✅

**Setup:**
1. Complete at least 1 session with safe place installation
2. Navigate to progress dashboard

**Expected:**
- ✅ "Sessions Completed" shows 1
- ✅ "Techniques Mastered" shows 1
- ✅ Safe place card displays with correct description
- ✅ Skills chart shows skills from session
- ✅ Strengths list populated
- ✅ Areas for improvement populated

**Edge Cases:**
- New student (no sessions) → Shows empty state
- API error → Shows error message
- Loading state → Shows spinner

---

### Test 3: Session Continuity ✅

**Test A: First Session**
1. Start first session in internship

**Expected:**
- ✅ Banner says "Welcome to Your First Session"
- ✅ Blue styling
- ✅ No techniques listed

**Test B: Second Session**
1. Complete first session (establish safe place)
2. Start second session

**Expected:**
- ✅ Banner says "Session 2 - Continuing Internship"
- ✅ Green styling
- ✅ Shows "Patient remembers everything"
- ✅ Lists "Safe Place" as established technique

---

### Test 4: Therapist Actions ✅

**Steps:**
1. Expand action selector
2. Select "Offer tissue"
3. Type message
4. Send message

**Expected:**
- ✅ Action selector expands/collapses
- ✅ Selected action has blue border
- ✅ Selected action appears in footer tags
- ✅ "Clear All" button works
- ✅ Request includes `therapist_actions: ["Offer tissue"]`
- ✅ Patient response acknowledges action

**Check Network:**
```json
// Request payload should include:
{
  "therapist_actions": ["Offer tissue"]
}
```

---

## 7. Troubleshooting

### Issue: Non-Verbal Cues Not Showing

**Symptoms:**
- Observations panel doesn't appear
- Empty arrays for cues

**Solutions:**
1. Check API response structure:
   ```javascript
   console.log(response.behavioral_observations);
   console.log(response.somatic_sensations);
   ```
2. Verify Python AI server is updated (version 2.0.0)
3. Check patient_simulator.py has latest prompt

---

### Issue: Progress Dashboard Shows "No Data"

**Symptoms:**
- Dashboard shows empty state despite completed sessions

**Solutions:**
1. Verify memory endpoint:
   ```bash
   curl http://localhost:8000/api/v1/internship/memory/{internship_id}/{user_id}
   ```
2. Check that `internship_id` and `user_id` are being passed to session initialization
3. Verify session end calls save summary endpoint

---

### Issue: Patient Doesn't Remember Previous Session

**Symptoms:**
- Patient says "I don't know what you mean" about safe place

**Solutions:**
1. Check that `internship_id` and `user_id` are sent in patient/initialize
2. Verify memory was saved:
   ```bash
   curl http://localhost:8000/api/v1/internship/memory/{internship_id}/{user_id}
   ```
3. Check Python logs for memory retrieval:
   ```bash
   pm2 logs ai-professor-python | grep "memory"
   ```

---

### Issue: Therapist Actions Not Working

**Symptoms:**
- Patient doesn't acknowledge actions
- Actions not in request payload

**Solutions:**
1. Check network tab - verify `therapist_actions` array in request
2. Ensure actions are strings (labels), not IDs
3. Verify Python AI server version supports actions parameter

---

## 8. Performance Optimization

### Lazy Loading Dashboard

```typescript
// Use React.lazy for dashboard
const ProgressDashboard = React.lazy(() => import('./ProgressDashboard'));

function App() {
  return (
    <Suspense fallback={<DashboardSkeleton />}>
      <ProgressDashboard internshipId={id} userId={uid} />
    </Suspense>
  );
}
```

### Memoization for Large Lists

```typescript
const SkillsChart = React.memo(({ skills }) => {
  // Component code
});
```

### Debounce API Calls

```typescript
const debouncedMemoryUpdate = useMemo(
  () => debounce(updatePatientMemory, 1000),
  []
);
```

---

## 9. Accessibility

### Keyboard Navigation

```typescript
// Add keyboard support to action buttons
<button
  onKeyDown={(e) => {
    if (e.key === 'Enter' || e.key === ' ') {
      toggleAction(action.label);
    }
  }}
>
```

### Screen Reader Support

```typescript
<button
  aria-label={`${isSelected ? 'Deselect' : 'Select'} ${action.label}`}
  aria-pressed={isSelected}
>
```

### Focus Management

```css
.action-btn:focus-visible {
  outline: 2px solid #3b82f6;
  outline-offset: 2px;
}
```

---

## 10. Browser Compatibility

**Supported Browsers:**
- Chrome 90+
- Firefox 88+
- Safari 14+
- Edge 90+

**Features to Polyfill:**
- CSS Grid (IE11 if needed)
- Fetch API
- Promises

---

## Summary

### Quick Start Checklist

- [ ] Install non-verbal cues display component
- [ ] Create progress dashboard page
- [ ] Add session continuity banner
- [ ] (Optional) Add therapist action selector
- [ ] Update API calls with new fields
- [ ] Test all features
- [ ] Deploy to staging
- [ ] User acceptance testing
- [ ] Deploy to production

### Estimated Timeline

| Phase | Duration |
|-------|----------|
| Setup & Planning | 0.5 days |
| Non-Verbal Cues | 1-2 days |
| Progress Dashboard | 2-3 days |
| Session Continuity | 1 day |
| Therapist Actions | 1-2 days |
| Testing & QA | 1-2 days |
| **Total** | **6-10 days** |

---

**Questions?** Contact the backend AI team or refer to:
- Full API Docs: `http://localhost:8000/docs`
- Integration Guide: `CROSS_SESSION_MEMORY_INTEGRATION.md`
- Improvements Summary: `IMPROVEMENTS_SUMMARY_2026.md`

---

**Last Updated:** January 21, 2026  
**Version:** 2.0.0  
**Status:** ✅ Ready for Implementation
