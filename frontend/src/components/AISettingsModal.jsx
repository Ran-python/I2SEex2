import { useCallback, useEffect, useState } from 'react'
import { api } from '../api/client.js'
import { useRole } from '../context/RoleContext.jsx'

const PROVIDERS = [
  {
    id: 'gemini',
    label: 'Google Gemini',
    short: 'Gemini',
    defaultModel: 'gemini-2.5-flash',
    placeholder: 'AIzaSy...',
    hint: 'Supports Multimodal Lecture Summaries, YouTube Transcripts, and Deep Homework Reviews.',
  },
  {
    id: 'claude',
    label: 'Anthropic Claude',
    short: 'Claude',
    defaultModel: 'claude-sonnet-4-20250514',
    placeholder: 'sk-ant-...',
    hint: 'Supports Transcript Lecture Summaries and Deep Architectural Homework Reviews.',
  },
  {
    id: 'openai',
    label: 'OpenAI GPT',
    short: 'OpenAI',
    defaultModel: 'gpt-4o-mini',
    placeholder: 'sk-proj-...',
    hint: 'Supports Whisper MP4 Transcription, Lecture Summaries, and Deep Homework Reviews.',
  },
]

export default function AISettingsModal() {
  const { aiSettings, saveAiSettings, aiSettingsOpen, setAiSettingsOpen } = useRole()
  const [draft, setDraft] = useState(aiSettings)
  const [showKey, setShowKey] = useState(false)
  const [models, setModels] = useState([])
  const [fetchingModels, setFetchingModels] = useState(false)
  const [testing, setTesting] = useState(false)
  const [testResult, setTestResult] = useState(null) // { tone, text }

  const fetchAvailableModels = useCallback(
    async (providerToFetch, apiKeyToFetch, currentModel, { forceRefresh = false, silent = false } = {}) => {
      const cleanKey = (apiKeyToFetch || '').trim()
      if (!cleanKey) {
        setModels([])
        return null
      }
      setFetchingModels(true)
      if (!silent) setTestResult(null)
      try {
        const res = await api.get(
          `/api/ai/models?provider=${encodeURIComponent(providerToFetch)}&refresh=${forceRefresh ? 'true' : 'false'}`,
          {
            headers: {
              'X-AI-Provider': providerToFetch,
              'X-AI-Api-Key': cleanKey,
            },
          },
        )
        const list = Array.isArray(res.models) ? res.models : []
        setModels(list)

        const chosenModel =
          currentModel && list.some((m) => m.id === currentModel)
            ? currentModel
            : res.default_model || list[0]?.id || ''

        if (chosenModel) {
          setDraft((prev) => {
            const updated = { ...prev, provider: providerToFetch, apiKey: cleanKey, model: chosenModel }
            saveAiSettings(updated)
            return updated
          })
        }
        if (!silent && list.length > 0) {
          setTestResult({
            tone: 'success',
            text: `Loaded ${list.length} available models from ${providerToFetch.toUpperCase()}. Active model: ${chosenModel}`,
          })
        }
        return chosenModel
      } catch (err) {
        setModels([])
        if (!silent) {
          setTestResult({
            tone: 'danger',
            text: `Could not fetch models: ${err.message}`,
          })
        }
        return null
      } finally {
        setFetchingModels(false)
      }
    },
    [saveAiSettings],
  )

  useEffect(() => {
    if (aiSettingsOpen) {
      setDraft(aiSettings)
      setShowKey(false)
      setTestResult(null)
      if (aiSettings.apiKey) {
        fetchAvailableModels(aiSettings.provider, aiSettings.apiKey, aiSettings.model, { silent: true })
      } else {
        setModels([])
      }
    }
  }, [aiSettingsOpen])

  useEffect(() => {
    if (!aiSettingsOpen) return undefined
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') {
        setAiSettingsOpen(false)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [aiSettingsOpen, setAiSettingsOpen])

  if (!aiSettingsOpen) return null

  const activeProvider = PROVIDERS.find((p) => p.id === draft.provider) || PROVIDERS[0]
  const hasSavedKey = Boolean(aiSettings?.apiKey)

  const handleSave = async (event) => {
    event.preventDefault()
    let modelToSave = draft.model
    if (draft.apiKey && (!modelToSave || models.length === 0)) {
      const resolved = await fetchAvailableModels(draft.provider, draft.apiKey, draft.model, { silent: true })
      if (resolved) modelToSave = resolved
    }
    saveAiSettings({
      ...draft,
      model: modelToSave || activeProvider.defaultModel,
    })
    setAiSettingsOpen(false)
  }

  const handleClearKey = () => {
    const cleared = {
      provider: draft.provider,
      apiKey: '',
      model: activeProvider.defaultModel,
    }
    setDraft(cleared)
    setModels([])
    saveAiSettings(cleared)
    setTestResult({
      tone: 'info',
      text: 'API key cleared from local browser storage.',
    })
  }

  const handleTest = async () => {
    let modelToTest = draft.model
    if (draft.apiKey && models.length === 0) {
      const resolved = await fetchAvailableModels(draft.provider, draft.apiKey, draft.model, { silent: true })
      if (resolved) modelToTest = resolved
    }
    const nextSettings = {
      ...draft,
      model: modelToTest || activeProvider.defaultModel,
    }
    saveAiSettings(nextSettings)
    setDraft(nextSettings)
    setTesting(true)
    setTestResult(null)
    try {
      const res = await api.post('/api/ai/test', {
        provider: nextSettings.provider,
        api_key: nextSettings.apiKey,
        model: nextSettings.model || null,
      })
      setTestResult({
        tone: 'success',
        text: `Connected to ${res.provider.toUpperCase()} (${res.model}) — "${res.reply}"`,
      })
    } catch (err) {
      setTestResult({
        tone: 'danger',
        text: `Connection failed: ${err.message}`,
      })
    } finally {
      setTesting(false)
    }
  }

  return (
    <div className="drawer-backdrop" onClick={() => setAiSettingsOpen(false)}>
      <aside
        className="drawer-panel"
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-modal="true"
        aria-labelledby="ai-drawer-title"
      >
        <div className="drawer-panel__header">
          <div>
            <div className="drawer-panel__eyebrow">
              <span className={`ai-trigger-btn__dot ${hasSavedKey ? 'is-ready' : 'is-empty'}`} />
              <span>{hasSavedKey ? 'API Key Configured' : 'No API Key Saved'}</span>
            </div>
            <h2 id="ai-drawer-title">AI Provider & API Key</h2>
            <p className="muted">
              Stored locally in your browser and sent securely per request for Lecture Summaries and Deep Homework Reviews.
            </p>
          </div>
          <button
            type="button"
            className="drawer-close-btn"
            onClick={() => setAiSettingsOpen(false)}
            aria-label="Close AI Settings"
          >
            ✕
          </button>
        </div>

        <form className="drawer-panel__body" onSubmit={handleSave}>
          <div className="field">
            <span>Select Provider</span>
            <div className="provider-tabs" role="radiogroup" aria-label="AI Provider">
              {PROVIDERS.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  role="radio"
                  aria-checked={draft.provider === p.id}
                  className={`provider-tab ${draft.provider === p.id ? 'is-active' : ''}`}
                  onClick={() => {
                    const nextKey = draft.provider === p.id ? draft.apiKey : ''
                    setDraft((d) => ({ ...d, provider: p.id, model: p.defaultModel }))
                    setModels([])
                    setTestResult(null)
                    if (nextKey) {
                      fetchAvailableModels(p.id, nextKey, p.defaultModel, { silent: true })
                    }
                  }}
                >
                  <strong>{p.short}</strong>
                  <small>{p.defaultModel}</small>
                </button>
              ))}
            </div>
            <p className="muted" style={{ fontSize: '0.82rem', marginTop: '0.2rem' }}>
              {activeProvider.hint}
            </p>
          </div>

          <div className="field">
            <div className="field__label-row">
              <span>{activeProvider.label} API Key</span>
              {draft.apiKey && (
                <button
                  type="button"
                  className="text-link-btn text-link-btn--danger"
                  onClick={handleClearKey}
                >
                  Clear key
                </button>
              )}
            </div>
            <div className="key-input-group">
              <div className="key-input-wrapper">
                <input
                  type={showKey ? 'text' : 'password'}
                  placeholder={activeProvider.placeholder}
                  value={draft.apiKey}
                  onChange={(e) => setDraft((d) => ({ ...d, apiKey: e.target.value }))}
                  onBlur={() => {
                    if (draft.apiKey.trim() && models.length === 0) {
                      fetchAvailableModels(draft.provider, draft.apiKey, draft.model, { silent: false })
                    }
                  }}
                  autoComplete="off"
                  spellCheck="false"
                />
                <button
                  type="button"
                  className="key-visibility-btn"
                  onClick={() => setShowKey((s) => !s)}
                  aria-label={showKey ? 'Hide API key' : 'Show API key'}
                  title={showKey ? 'Mask API key' : 'Reveal API key'}
                >
                  {showKey ? 'Hide' : 'Show'}
                </button>
              </div>
              <button
                type="button"
                className="btn btn--secondary btn--sm"
                disabled={!draft.apiKey.trim() || fetchingModels}
                onClick={() =>
                  fetchAvailableModels(draft.provider, draft.apiKey, draft.model, {
                    forceRefresh: true,
                    silent: false,
                  })
                }
              >
                {fetchingModels ? 'Fetching…' : 'Refresh Models'}
              </button>
            </div>
          </div>

          <label className="field">
            <span>
              Active Model{' '}
              <span className="optional">
                {models.length > 0
                  ? `(${models.length} live models available)`
                  : '(enter key & click Refresh Models)'}
              </span>
            </span>
            <select
              className="select-input"
              value={draft.model || activeProvider.defaultModel}
              onChange={(e) => {
                const nextModel = e.target.value
                setDraft((d) => {
                  const updated = { ...d, model: nextModel }
                  saveAiSettings(updated)
                  return updated
                })
              }}
            >
              {models.length > 0 ? (
                models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))
              ) : (
                <option value={draft.model || activeProvider.defaultModel}>
                  {draft.model || activeProvider.defaultModel} (Default)
                </option>
              )}
            </select>
          </label>

          {testResult && (
            <div className={`notice notice--${testResult.tone}`} role="status">
              {testResult.text}
            </div>
          )}

          <div className="drawer-panel__footer">
            <button
              type="button"
              className="btn btn--secondary"
              onClick={handleTest}
              disabled={testing || fetchingModels || !draft.apiKey.trim()}
            >
              {testing ? 'Testing…' : 'Test Connection'}
            </button>
            <div className="modal-actions__right">
              <button type="button" className="btn btn--ghost" onClick={() => setAiSettingsOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn btn--primary">
                Save Settings
              </button>
            </div>
          </div>
        </form>
      </aside>
    </div>
  )
}
