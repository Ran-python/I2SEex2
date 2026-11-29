import { useEffect, useState } from 'react'
import { ROLES, useRole } from '../context/RoleContext.jsx'
import { navigate } from '../router.jsx'
import ThemeSwitcher from './ThemeSwitcher.jsx'

export default function RoleSwitcher() {
  const {
    isLecturer,
    unlocked,
    setRole,
    unlockLecturer,
    lockLecturer,
    pinModalOpen,
    setPinModalOpen,
    aiSettings,
    setAiSettingsOpen,
  } = useRole()

  const [pinInput, setPinInput] = useState('')
  const [pinError, setPinError] = useState('')

  useEffect(() => {
    if (!pinModalOpen) return undefined
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        setPinModalOpen(false)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [pinModalOpen, setPinModalOpen])

  const choose = (next) => {
    setPinError('')
    const ok = setRole(next)
    if (ok && next === ROLES.LECTURER && window.location.pathname.startsWith('/attendance/checkin')) {
      navigate('/attendance', { replace: true })
    }
  }

  const handlePinSubmit = (event) => {
    event.preventDefault()
    if (unlockLecturer(pinInput)) {
      setPinInput('')
      setPinError('')
      if (window.location.pathname.startsWith('/attendance/checkin')) {
        navigate('/attendance', { replace: true })
      }
    } else {
      setPinError('Incorrect PIN code. Enter the 4-digit lecturer code.')
    }
  }

  const handleLock = () => {
    lockLecturer()
    if (window.location.pathname.startsWith('/summary')) {
      navigate('/attendance', { replace: true })
    }
  }

  const hasApiKey = Boolean(aiSettings?.apiKey)
  const providerCode = (aiSettings?.provider || 'gemini').toUpperCase()

  return (
    <>
      <div className="navbar__controls">
        <div className="role-switch" role="radiogroup" aria-label="Role view">
          <div className="role-switch__track">
            <button
              type="button"
              role="radio"
              aria-checked={isLecturer}
              className={`role-switch__option ${isLecturer ? 'is-active' : ''}`}
              onClick={() => choose(ROLES.LECTURER)}
            >
              <span>{unlocked ? 'Lecturer' : '🔒 Lecturer'}</span>
            </button>
            <button
              type="button"
              role="radio"
              aria-checked={!isLecturer}
              className={`role-switch__option ${!isLecturer ? 'is-active' : ''}`}
              onClick={() => choose(ROLES.STUDENT)}
            >
              <span>Student</span>
            </button>
          </div>
          {unlocked && (
            <button
              type="button"
              className="icon-pill-btn"
              onClick={handleLock}
              title="Lock Lecturer View (require PIN again)"
              aria-label="Lock Lecturer View"
            >
              <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                <rect x="3" y="11" width="18" height="11" rx="2" ry="2" />
                <path d="M7 11V7a5 5 0 0 1 10 0v4" />
              </svg>
            </button>
          )}
        </div>

        <ThemeSwitcher />

        <button
          type="button"
          className={`ai-trigger-btn ${hasApiKey ? 'is-configured' : ''}`}
          onClick={() => setAiSettingsOpen(true)}
          title={
            hasApiKey
              ? `AI Settings — ${providerCode} API key active`
              : 'Configure AI Provider & API Key (Gemini / Claude / OpenAI)'
          }
          aria-label="Open AI Settings & API Key drawer"
        >
          <span
            className={`ai-trigger-btn__dot ${hasApiKey ? 'is-ready' : 'is-empty'}`}
            aria-hidden="true"
          />
          <svg
            width="15"
            height="15"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M21 2l-2 2m-7.61 7.61a5.5 5.5 0 1 1-7.778 7.778 5.5 5.5 0 0 1 7.777-7.777zm0 0L15.5 7.5m0 0l3 3L22 7l-3-3m-3.5 3.5L19 4" />
          </svg>
          <span className="ai-trigger-btn__label">{providerCode}</span>
        </button>
      </div>

      {pinModalOpen && (
        <div className="modal-backdrop" onClick={() => setPinModalOpen(false)}>
          <div className="modal-card card" onClick={(e) => e.stopPropagation()} role="dialog" aria-modal="true" aria-labelledby="pin-modal-title">
            <div className="card__header">
              <div>
                <h2 id="pin-modal-title">Unlock Lecturer Mode</h2>
                <p className="muted">Enter the 4-digit Lecturer Access PIN to manage sessions, polls, and evaluations.</p>
              </div>
              <button
                type="button"
                className="notice__close"
                onClick={() => setPinModalOpen(false)}
                aria-label="Close"
              >
                ✕
              </button>
            </div>
            <form className="modal-form" onSubmit={handlePinSubmit}>
              <label className="field">
                <span>Lecturer PIN Code</span>
                <input
                  type="password"
                  inputMode="numeric"
                  maxLength={8}
                  placeholder="••••"
                  value={pinInput}
                  onChange={(e) => {
                    setPinInput(e.target.value)
                    setPinError('')
                  }}
                  autoFocus
                  required
                />
              </label>
              {pinError && <div className="notice notice--danger">{pinError}</div>}
              <div className="modal-actions">
                <div />
                <div className="modal-actions__right">
                  <button type="button" className="btn btn--ghost" onClick={() => setPinModalOpen(false)}>
                    Cancel
                  </button>
                  <button type="submit" className="btn btn--primary">
                    Unlock Lecturer View
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  )
}
