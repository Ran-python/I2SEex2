import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../../api/client.js'
import { useRole } from '../../context/RoleContext.jsx'

function toLocalInputValue(dateObj) {
  const pad = (n) => String(n).padStart(2, '0')
  return (
    `${dateObj.getFullYear()}-${pad(dateObj.getMonth() + 1)}-${pad(dateObj.getDate())}` +
    `T${pad(dateObj.getHours())}:${pad(dateObj.getMinutes())}`
  )
}

function defaultDueDateInput() {
  const d = new Date()
  d.setDate(d.getDate() + 7)
  d.setHours(23, 59, 0, 0)
  return toLocalInputValue(d)
}

function isoToLocalInput(iso) {
  if (!iso) return defaultDueDateInput()
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return defaultDueDateInput()
  return toLocalInputValue(d)
}

function formatDueDate(iso) {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function isAssignmentOpenNow(assignment, nowMs) {
  if (!assignment?.due_date) return false
  const dueMs = new Date(assignment.due_date).getTime()
  if (Number.isNaN(dueMs)) return Boolean(assignment.is_open)
  return nowMs <= dueMs
}

function formatCountdown(dueIso, nowMs) {
  if (!dueIso) return ''
  const dueMs = new Date(dueIso).getTime()
  if (Number.isNaN(dueMs)) return ''
  const diffSec = Math.floor((dueMs - nowMs) / 1000)
  if (diffSec < 0) return 'Deadline passed'
  if (diffSec < 60) return `Due in ${diffSec}s`
  const mins = Math.floor(diffSec / 60)
  if (mins < 60) return `Due in ${mins}m`
  const hours = Math.floor(mins / 60)
  const remMins = mins % 60
  if (hours < 24) return `Due in ${hours}h ${remMins}m`
  const days = Math.floor(hours / 24)
  const remHours = hours % 24
  return `Due in ${days}d ${remHours}h`
}

export default function HomeworkReviewPage() {
  const { isLecturer, studentIdentity, setStudentIdentity } = useRole()
  const fileInputRef = useRef(null)

  const [courses, setCourses] = useState([])
  const [selectedCourseId, setSelectedCourseId] = useState(studentIdentity?.courseId || null)

  // Assignments state
  const [assignments, setAssignments] = useState([])
  const [selectedAssignmentId, setSelectedAssignmentId] = useState(null)
  const [loadingAssignments, setLoadingAssignments] = useState(false)

  // Lecturer Create / Edit Assignment Modal state
  const [assignmentModalOpen, setAssignmentModalOpen] = useState(false)
  const [editingAssignment, setEditingAssignment] = useState(null)
  const [formTitle, setFormTitle] = useState('')
  const [formDescription, setFormDescription] = useState('')
  const [formDueDate, setFormDueDate] = useState(defaultDueDateInput)

  // Student submission form state (scoped strictly to selectedAssignmentId)
  const [studentName, setStudentName] = useState(studentIdentity?.studentName || '')
  const [githubUrl, setGithubUrl] = useState('')
  const [codeText, setCodeText] = useState('')
  const [selectedFile, setSelectedFile] = useState(null)

  // Submissions & AI Review state for the selected assignment
  const [submissionsData, setSubmissionsData] = useState(null)
  const [activeSubmission, setActiveSubmission] = useState(null)
  const [showCodePreview, setShowCodePreview] = useState(false)
  const [comparisonReport, setComparisonReport] = useState(null)

  const [busyAction, setBusyAction] = useState(null)
  const [banner, setBanner] = useState(null)
  const [nowMs, setNowMs] = useState(() => Date.now())

  const roleHeaders = useMemo(
    () => ({ 'X-User-Role': isLecturer ? 'lecturer' : 'student' }),
    [isLecturer],
  )

  useEffect(() => {
    const timer = setInterval(() => setNowMs(Date.now()), 15000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!assignmentModalOpen) return undefined
    const onKeyDown = (e) => {
      if (e.key === 'Escape') setAssignmentModalOpen(false)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [assignmentModalOpen])

  useEffect(() => {
    if (studentIdentity?.studentName && !isLecturer) {
      setStudentName(studentIdentity.studentName)
    }
    if (studentIdentity?.courseId && !isLecturer) {
      setSelectedCourseId(studentIdentity.courseId)
    }
  }, [studentIdentity?.studentName, studentIdentity?.courseId, isLecturer])

  useEffect(() => {
    api
      .get('/api/courses')
      .then((list) => {
        if (!Array.isArray(list) || list.length === 0) return
        setCourses(list)
        if (!selectedCourseId || !list.some((c) => c.id === selectedCourseId)) {
          setSelectedCourseId(list[0].id)
        }
      })
      .catch(() => {})
  }, [selectedCourseId])

  const loadAssignments = useCallback(
    async (preferredId = null) => {
      if (!selectedCourseId) return
      setLoadingAssignments(true)
      const params = new URLSearchParams()
      params.set('course_id', String(selectedCourseId))
      params.set('view_role', isLecturer ? 'lecturer' : 'student')
      if (studentIdentity?.studentId) params.set('student_id', String(studentIdentity.studentId))
      const effectiveName = (isLecturer ? '' : studentName || studentIdentity?.studentName || '').trim()
      if (effectiveName) params.set('student_name', effectiveName)

      try {
        const res = await api.get(`/api/homework/assignments?${params.toString()}`, {
          headers: roleHeaders,
        })
        const list = Array.isArray(res?.assignments) ? res.assignments : []
        setAssignments(list)
        setSelectedAssignmentId((prev) => {
          if (preferredId && list.some((a) => a.id === preferredId)) return preferredId
          if (prev && list.some((a) => a.id === prev)) return prev
          return list[0]?.id ?? null
        })
      } catch {
        setAssignments([])
      } finally {
        setLoadingAssignments(false)
      }
    },
    [selectedCourseId, isLecturer, studentIdentity?.studentId, studentIdentity?.studentName, studentName, roleHeaders],
  )

  useEffect(() => {
    loadAssignments()
  }, [loadAssignments])

  const loadSubmissions = useCallback(async () => {
    if (!selectedCourseId || !selectedAssignmentId) {
      setSubmissionsData(null)
      setActiveSubmission(null)
      return
    }
    const params = new URLSearchParams()
    params.set('course_id', String(selectedCourseId))
    params.set('assignment_id', String(selectedAssignmentId))
    params.set('view_role', isLecturer ? 'lecturer' : 'student')
    if (studentIdentity?.studentId) params.set('student_id', String(studentIdentity.studentId))
    const effectiveName = (studentName || studentIdentity?.studentName || '').trim()
    if (effectiveName) params.set('student_name', effectiveName)

    try {
      const res = await api.get(`/api/homework/submissions?${params.toString()}`, {
        headers: roleHeaders,
      })
      setSubmissionsData(res)
      if (res.submissions?.length > 0) {
        setActiveSubmission((prev) => res.submissions.find((s) => s.id === prev?.id) || res.submissions[0])
      } else {
        setActiveSubmission(null)
      }
    } catch {
      setSubmissionsData(null)
      setActiveSubmission(null)
    }
  }, [selectedCourseId, selectedAssignmentId, isLecturer, studentIdentity?.studentId, studentIdentity?.studentName, studentName, roleHeaders])

  useEffect(() => {
    setComparisonReport(null)
    setShowCodePreview(false)
    loadSubmissions()
  }, [loadSubmissions])

  const selectedAssignment = useMemo(
    () => assignments.find((a) => a.id === selectedAssignmentId) || null,
    [assignments, selectedAssignmentId],
  )

  const selectedIsOpen = selectedAssignment ? isAssignmentOpenNow(selectedAssignment, nowMs) : false

  const openCreateModal = () => {
    setEditingAssignment(null)
    setFormTitle('')
    setFormDescription('')
    setFormDueDate(defaultDueDateInput())
    setAssignmentModalOpen(true)
  }

  const openEditModal = (assignment) => {
    setEditingAssignment(assignment)
    setFormTitle(assignment.title || '')
    setFormDescription(assignment.description || '')
    setFormDueDate(isoToLocalInput(assignment.due_date))
    setAssignmentModalOpen(true)
  }

  const handleSaveAssignment = async (event) => {
    event.preventDefault()
    if (!formTitle.trim()) {
      setBanner({ tone: 'danger', text: 'Please enter an assignment title.' })
      return
    }
    const parsedDue = new Date(formDueDate)
    if (Number.isNaN(parsedDue.getTime())) {
      setBanner({ tone: 'danger', text: 'Please choose a valid due date and time.' })
      return
    }

    setBusyAction('save-assignment')
    setBanner(null)
    try {
      if (editingAssignment) {
        const updated = await api.patch(
          `/api/homework/assignments/${editingAssignment.id}`,
          {
            title: formTitle.trim(),
            description: formDescription.trim(),
            due_date: parsedDue.toISOString(),
          },
          { headers: roleHeaders },
        )
        setAssignmentModalOpen(false)
        setNowMs(Date.now())
        await loadAssignments(updated.id)
        await loadSubmissions()
        setBanner({ tone: 'success', text: `Updated assignment "${updated.title}".` })
      } else {
        const created = await api.post(
          '/api/homework/assignments',
          {
            course_id: selectedCourseId,
            title: formTitle.trim(),
            description: formDescription.trim() || null,
            due_date: parsedDue.toISOString(),
          },
          { headers: roleHeaders },
        )
        setAssignmentModalOpen(false)
        setNowMs(Date.now())
        await loadAssignments(created.id)
        setBanner({
          tone: 'success',
          text: `Created assignment "${created.title}" (Due ${formatDueDate(created.due_date)}).`,
        })
      }
    } catch (err) {
      setBanner({ tone: 'danger', text: err.message })
    } finally {
      setBusyAction(null)
    }
  }

  const handleDeleteAssignment = async (assignment) => {
    if (!window.confirm(`Delete assignment "${assignment.title}" and all of its submissions?`)) {
      return
    }
    setBusyAction(`del-assign-${assignment.id}`)
    setBanner(null)
    try {
      await api.del(`/api/homework/assignments/${assignment.id}`, { headers: roleHeaders })
      await loadAssignments()
      setBanner({ tone: 'info', text: `Deleted assignment "${assignment.title}".` })
    } catch (err) {
      setBanner({ tone: 'danger', text: err.message })
    } finally {
      setBusyAction(null)
    }
  }

  const handleSubmitHomework = async (event) => {
    event.preventDefault()
    if (!selectedAssignment) {
      setBanner({ tone: 'danger', text: 'Please select an assignment first.' })
      return
    }
    if (!isAssignmentOpenNow(selectedAssignment, Date.now())) {
      setNowMs(Date.now())
      setBanner({ tone: 'danger', text: 'Submission deadline has passed.' })
      return
    }
    if (!studentName.trim()) {
      setBanner({ tone: 'danger', text: 'Please enter or select your student name.' })
      return
    }
    if (!selectedFile && !githubUrl.trim() && !codeText.trim()) {
      setBanner({
        tone: 'danger',
        text: 'Please upload a code/ZIP/PDF file, enter a GitHub repository URL, or paste your code.',
      })
      return
    }

    setBusyAction('submit')
    setBanner(null)
    try {
      const form = new FormData()
      form.append('assignment_id', String(selectedAssignment.id))
      form.append('student_name', studentName.trim())
      if (studentIdentity?.studentId && !isLecturer) {
        form.append('student_id', String(studentIdentity.studentId))
      }
      if (githubUrl.trim()) form.append('github_url', githubUrl.trim())
      if (codeText.trim()) form.append('code_text', codeText.trim())
      if (selectedFile) form.append('file', selectedFile)

      const created = await api.uploadForm('/api/homework/submit', form)
      setSelectedFile(null)
      setGithubUrl('')
      setCodeText('')
      if (fileInputRef.current) fileInputRef.current.value = ''
      setActiveSubmission(created)
      await loadAssignments(selectedAssignment.id)
      await loadSubmissions()
      setBanner({
        tone: 'success',
        text: `AI evaluation & assignment-scoped peer comparison completed for "${selectedAssignment.title}"!`,
      })
    } catch (err) {
      setBanner({ tone: 'danger', text: err.message })
      await loadAssignments(selectedAssignment.id)
    } finally {
      setBusyAction(null)
    }
  }

  const handleRunComparisonMatrix = async () => {
    if (!selectedAssignment) return
    setBusyAction('compare')
    setBanner(null)
    try {
      const res = await api.post(
        '/api/homework/compare',
        { assignment_id: selectedAssignment.id },
        { headers: roleHeaders },
      )
      setComparisonReport(res)
      setBanner({
        tone: 'success',
        text: `Generated Cross-Student Comparison Matrix across ${res.submission_count} submissions for "${res.assignment_title}".`,
      })
    } catch (err) {
      setBanner({ tone: 'danger', text: err.message })
    } finally {
      setBusyAction(null)
    }
  }

  const handleDeleteSubmission = async (submissionId) => {
    try {
      await api.del(`/api/homework/submissions/${submissionId}`, { headers: roleHeaders })
      await loadAssignments(selectedAssignment?.id)
      await loadSubmissions()
    } catch (err) {
      setBanner({ tone: 'danger', text: err.message })
    }
  }

  const submissions = submissionsData?.submissions || []
  const classStats = submissionsData?.class_stats || { total_submissions: 0, average_score: null }
  const openCount = assignments.filter((a) => isAssignmentOpenNow(a, nowMs)).length
  const studentSubmittedSub = !isLecturer ? selectedAssignment?.my_submission || submissions[0] || null : null

  return (
    <div className="dashboard">
      {/* Top Course & Assignment Actions Bar */}
      <section className="card context-bar">
        <div className="context-bar__row">
          <div className="context-group">
            <label className="context-group__label" htmlFor="hw-course-select">
              Course
            </label>
            <select
              id="hw-course-select"
              className="select-input select-input--strong"
              value={selectedCourseId || ''}
              onChange={(e) => {
                const cid = Number(e.target.value)
                const found = courses.find((c) => c.id === cid)
                setSelectedCourseId(cid)
                setSelectedAssignmentId(null)
                setComparisonReport(null)
                if (!isLecturer) {
                  setStudentIdentity({
                    courseId: cid,
                    courseName: found?.name || '',
                    studentId: null,
                    studentName: '',
                  })
                }
              }}
              dir="auto"
            >
              {courses.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>

          <div className="context-group">
            <span className="context-group__label">Assignments Overview</span>
            <div className="context-group__controls">
              <span className="badge badge--info">{assignments.length} Total</span>
              <span className="badge badge--success">{openCount} Open</span>
              {assignments.length - openCount > 0 && (
                <span className="badge badge--muted">{assignments.length - openCount} Closed</span>
              )}
            </div>
          </div>

          {isLecturer && (
            <div className="context-group">
              <span className="context-group__label">Lecturer Controls</span>
              <div className="context-group__controls">
                <button type="button" className="btn btn--primary btn--sm" onClick={openCreateModal}>
                  + Create New Assignment
                </button>
                {selectedAssignment && (
                  <button
                    type="button"
                    className="btn btn--secondary btn--sm"
                    disabled={busyAction === 'compare' || classStats.total_submissions < 2}
                    onClick={handleRunComparisonMatrix}
                    title="Compare all submissions strictly within the selected assignment"
                  >
                    {busyAction === 'compare'
                      ? 'Comparing…'
                      : `Comparison Matrix (${classStats.total_submissions})`}
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      </section>

      {banner && (
        <div className={`notice notice--${banner.tone} notice--dismissible`} role="status">
          <span>{banner.text}</span>
          <button type="button" className="notice__close" onClick={() => setBanner(null)} aria-label="Dismiss">
            ✕
          </button>
        </div>
      )}

      {/* Published Assignments Section */}
      <section className="card">
        <div className="card__header">
          <div>
            <h2>{isLecturer ? 'Course Assignments' : 'Assigned Homework'}</h2>
            <p className="muted">
              {isLecturer
                ? 'Create assignments with deadlines and inspect student submissions & AI evaluations per assignment.'
                : 'Select an open assignment created by your lecturer to submit your solution before the deadline.'}
            </p>
          </div>
          {isLecturer && (
            <button type="button" className="btn btn--secondary btn--sm" onClick={openCreateModal}>
              + New Assignment
            </button>
          )}
        </div>

        {loadingAssignments && assignments.length === 0 ? (
          <div className="empty-state">
            <p className="muted">Loading course assignments…</p>
          </div>
        ) : assignments.length === 0 ? (
          <div className="empty-state">
            <p>No assignments published for this course yet.</p>
            <p className="muted">
              {isLecturer
                ? 'Click "+ Create New Assignment" to publish the first homework assignment with a deadline.'
                : 'Your lecturer has not published any homework assignments yet. Check back soon.'}
            </p>
            {isLecturer && (
              <div style={{ marginTop: '0.5rem' }}>
                <button type="button" className="btn btn--primary" onClick={openCreateModal}>
                  + Create First Assignment
                </button>
              </div>
            )}
          </div>
        ) : (
          <div className="assignments-grid" role="listbox" aria-label="Assignments list">
            {assignments.map((a) => {
              const openNow = isAssignmentOpenNow(a, nowMs)
              const selected = a.id === selectedAssignmentId
              const countdown = formatCountdown(a.due_date, nowMs)
              const hasSubmitted = Boolean(a.my_submission)

              let statusBadge
              if (!isLecturer) {
                if (hasSubmitted) {
                  statusBadge = (
                    <span className="badge badge--success">
                      ✓ Submitted{a.my_submission?.score_estimate != null ? ` · ${a.my_submission.score_estimate}/100` : ''}
                    </span>
                  )
                } else if (openNow) {
                  statusBadge = <span className="badge badge--live">● Open</span>
                } else {
                  statusBadge = <span className="badge badge--danger">Closed (Deadline Passed)</span>
                }
              } else {
                statusBadge = openNow ? (
                  <span className="badge badge--live">● Open</span>
                ) : (
                  <span className="badge badge--muted">Closed (Deadline Passed)</span>
                )
              }

              return (
                <button
                  key={a.id}
                  type="button"
                  role="option"
                  aria-selected={selected}
                  className={`assignment-card ${selected ? 'is-selected' : ''} ${!openNow ? 'assignment-card--closed' : ''}`}
                  onClick={() => setSelectedAssignmentId(a.id)}
                >
                  <div>
                    <div className="assignment-card__top">
                      {statusBadge}
                      {isLecturer && (
                        <div className="comment-card__badges">
                          <span className="badge badge--info">{a.submission_count ?? 0} Submitted</span>
                          {a.average_score !== null && a.average_score !== undefined && (
                            <span className="badge badge--success">Avg {a.average_score}/100</span>
                          )}
                        </div>
                      )}
                      {!isLecturer && hasSubmitted && !openNow && (
                        <span className="badge badge--muted">Closed</span>
                      )}
                    </div>
                    <h3 className="assignment-card__title" dir="auto">
                      {a.title}
                    </h3>
                    {a.description && (
                      <p className="assignment-card__desc" dir="auto" style={{ marginTop: '0.35rem' }}>
                        {a.description}
                      </p>
                    )}
                  </div>

                  <div className="assignment-card__meta">
                    <span>Due {formatDueDate(a.due_date)}</span>
                    <span className={`assignment-card__countdown ${openNow ? 'is-open' : 'is-closed'}`}>
                      {countdown}
                    </span>
                  </div>
                </button>
              )
            })}
          </div>
        )}
      </section>

      {/* Lecturer Cross-Student Comparison Matrix Report */}
      {isLecturer && comparisonReport && (
        <section className="card">
          <div className="card__header">
            <div>
              <div className="comment-card__badges" style={{ marginBottom: '0.35rem' }}>
                <span className="badge badge--info">{comparisonReport.ai_model}</span>
                <span className="badge badge--success">
                  Scoped to: {comparisonReport.assignment_title}
                </span>
              </div>
              <h2>
                Cross-Student Comparison Matrix — {comparisonReport.assignment_title}
              </h2>
              <p className="muted">
                Comparing {comparisonReport.submission_count} student submissions strictly within this assignment (Architecture, Standout Implementations, Common Pitfalls & Similarity Check).
              </p>
            </div>
            <button
              type="button"
              className="btn btn--ghost btn--sm"
              onClick={() => setComparisonReport(null)}
            >
              Close Matrix
            </button>
          </div>
          <div className="report-section__content" dir="auto">
            {comparisonReport.comparison_markdown}
          </div>
        </section>
      )}

      {/* Selected Assignment Workspace */}
      {selectedAssignment && (
        <div className="dashboard__grid">
          {/* Left Column: Assignment Details + Submission Form (Student or Lecturer Test) */}
          <section className="card">
            <div className="card__header">
              <div>
                <div className="comment-card__badges" style={{ marginBottom: '0.4rem' }}>
                  {selectedIsOpen ? (
                    <span className="badge badge--live">
                      ● Open · {formatCountdown(selectedAssignment.due_date, nowMs)}
                    </span>
                  ) : (
                    <span className="badge badge--danger">🔒 Closed (Deadline Passed)</span>
                  )}
                  <span className="badge badge--muted">Due {formatDueDate(selectedAssignment.due_date)}</span>
                </div>
                <h2 dir="auto">{selectedAssignment.title}</h2>
              </div>

              {isLecturer && (
                <div className="row-actions">
                  <button
                    type="button"
                    className="btn btn--ghost btn--sm"
                    onClick={() => openEditModal(selectedAssignment)}
                    title="Edit title, instructions, or deadline"
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    className="btn btn--ghost btn--sm"
                    disabled={busyAction === `del-assign-${selectedAssignment.id}`}
                    onClick={() => handleDeleteAssignment(selectedAssignment)}
                    title="Delete assignment"
                  >
                    🗑️
                  </button>
                </div>
              )}
            </div>

            {selectedAssignment.description && (
              <div className="assignment-rubric-box">
                <span className="assignment-rubric-box__label">Instructions & Grading Rubric</span>
                <div className="assignment-rubric-box__text" dir="auto">
                  {selectedAssignment.description}
                </div>
              </div>
            )}

            {!selectedIsOpen ? (
              <div className="notice notice--danger" role="alert">
                <strong>Submission deadline has passed.</strong> This assignment closed on{' '}
                {formatDueDate(selectedAssignment.due_date)} — new uploads and edits are disabled.
                {isLecturer && ' As a lecturer, you can click "Edit" above to extend the deadline.'}
              </div>
            ) : (
              !isLecturer &&
              studentSubmittedSub && (
                <div className="notice notice--info" style={{ marginBottom: '0.85rem' }}>
                  You already submitted <code>{studentSubmittedSub.source_label}</code>. You may upload an updated solution below until the deadline ({formatDueDate(selectedAssignment.due_date)}).
                </div>
              )
            )}

            <form className="quick-form" onSubmit={handleSubmitHomework}>
              <label className="field">
                <span>
                  Student Name <span className="required">*</span>
                </span>
                <input
                  type="text"
                  placeholder="Dana Cohen / דנה כהן"
                  value={studentName}
                  onChange={(e) => setStudentName(e.target.value)}
                  disabled={!selectedIsOpen || busyAction === 'submit'}
                  required
                  dir="auto"
                />
              </label>

              <label className="field">
                <span>
                  GitHub Repository URL <span className="optional">(optional — public repo)</span>
                </span>
                <input
                  type="url"
                  placeholder="https://github.com/username/oop-homework"
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                  disabled={!selectedIsOpen || busyAction === 'submit'}
                />
              </label>

              <div className="field">
                <span>Or Upload Code / Archive File (.py, .java, .cpp, .js, .zip, .pdf, .txt)</span>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".py,.java,.c,.cpp,.h,.hpp,.cs,.js,.jsx,.ts,.tsx,.zip,.pdf,.txt,.md"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
                  disabled={!selectedIsOpen || busyAction === 'submit'}
                  hidden
                />
                <div className="btn-row" style={{ marginTop: '0.2rem' }}>
                  <button
                    type="button"
                    className="btn btn--secondary"
                    disabled={!selectedIsOpen || busyAction === 'submit'}
                    onClick={() => fileInputRef.current?.click()}
                  >
                    {selectedFile ? `📎 ${selectedFile.name}` : '📂 Choose Code or .ZIP File'}
                  </button>
                  {selectedFile && selectedIsOpen && (
                    <button
                      type="button"
                      className="btn btn--ghost btn--sm"
                      disabled={busyAction === 'submit'}
                      onClick={() => {
                        setSelectedFile(null)
                        if (fileInputRef.current) fileInputRef.current.value = ''
                      }}
                    >
                      Remove
                    </button>
                  )}
                </div>
              </div>

              <label className="field">
                <span>
                  Or Paste Source Code / Solution <span className="optional">(optional)</span>
                </span>
                <textarea
                  className="textarea-input"
                  rows={6}
                  placeholder={
                    selectedIsOpen
                      ? 'Paste your source code or design explanation here…'
                      : 'Submissions are closed because the deadline has passed.'
                  }
                  value={codeText}
                  onChange={(e) => setCodeText(e.target.value)}
                  disabled={!selectedIsOpen || busyAction === 'submit'}
                />
              </label>

              <button
                type="submit"
                className="btn btn--primary btn--lg btn--block"
                disabled={!selectedIsOpen || busyAction === 'submit'}
              >
                {!selectedIsOpen
                  ? '🔒 Closed — Deadline Passed'
                  : busyAction === 'submit'
                    ? 'Running AI Evaluation & Peer Comparison…'
                    : !isLecturer && studentSubmittedSub
                      ? `Update Submission for "${selectedAssignment.title}"`
                      : `Submit to "${selectedAssignment.title}"`}
              </button>
            </form>
          </section>

          {/* Right Column: Assignment-Scoped Submissions & AI Feedback + Peer Comparison */}
          <section className="card">
            <div className="card__header">
              <div>
                <h2>
                  {isLecturer
                    ? `Submissions for "${selectedAssignment.title}" (${submissions.length})`
                    : 'Your AI Feedback & Peer Comparison'}
                </h2>
                <p className="muted">
                  {isLecturer
                    ? 'Inspect each student’s submitted solution, AI grade, peer comparison, and technical audit.'
                    : 'Individual AI code evaluation and anonymized comparison strictly against peers in this assignment.'}
                </p>
              </div>
              {isLecturer && classStats.average_score !== null && (
                <span className="badge badge--success">Class Avg: {classStats.average_score}/100</span>
              )}
            </div>

            {isLecturer && submissions.length > 0 && (
              <div className="lesson-strip" style={{ marginBottom: '0.95rem' }}>
                {submissions.map((sub) => (
                  <button
                    key={sub.id}
                    type="button"
                    className={`lesson-pill ${activeSubmission?.id === sub.id ? 'is-selected' : ''}`}
                    onClick={() => {
                      setActiveSubmission(sub)
                      setShowCodePreview(false)
                    }}
                  >
                    <span dir="auto">{sub.student_name}</span>
                    {sub.score_estimate !== null && (
                      <span className="lesson-pill__count">{sub.score_estimate}/100</span>
                    )}
                  </button>
                ))}
              </div>
            )}

            {!activeSubmission ? (
              <div className="empty-state">
                <p>
                  {isLecturer
                    ? 'No student submissions for this assignment yet.'
                    : 'You have not submitted work for this assignment yet.'}
                </p>
                <p className="muted">
                  {isLecturer
                    ? 'Once students submit before the deadline, their code, estimated score, and AI reviews appear here.'
                    : selectedIsOpen
                      ? 'Upload a file, link a GitHub repository, or paste your solution on the left to receive AI feedback and peer comparison.'
                      : 'This assignment has closed without a recorded submission under your selected student profile.'}
                </p>
              </div>
            ) : (
              <div className="evaluation-report">
                <div className="card__header">
                  <div>
                    <div className="comment-card__badges">
                      <span className="badge badge--info">{activeSubmission.assignment_title}</span>
                      {activeSubmission.score_estimate !== null && (
                        <span className="badge badge--success">
                          Score: {activeSubmission.score_estimate}/100
                        </span>
                      )}
                      {activeSubmission.design_metrics?.architecture_pattern && (
                        <span className="badge badge--muted">
                          🏗️ {activeSubmission.design_metrics.architecture_pattern}
                        </span>
                      )}
                      {activeSubmission.design_metrics?.peers_compared !== undefined && (
                        <span className="badge badge--warning">
                          Compared against {activeSubmission.design_metrics.peers_compared} peer(s) in this assignment
                        </span>
                      )}
                    </div>
                    <h3 style={{ marginTop: '0.45rem' }} dir="auto">
                      {activeSubmission.student_name} — <code>{activeSubmission.source_label}</code>
                    </h3>
                    {activeSubmission.created_at && (
                      <p className="muted" style={{ fontSize: '0.8rem', marginTop: '0.15rem' }}>
                        Submitted {formatDueDate(activeSubmission.created_at)}
                      </p>
                    )}
                  </div>
                  {isLecturer && (
                    <div className="row-actions">
                      {activeSubmission.extracted_content && (
                        <button
                          type="button"
                          className="btn btn--secondary btn--sm"
                          onClick={() => setShowCodePreview((v) => !v)}
                        >
                          {showCodePreview ? 'Hide Code' : 'View Code'}
                        </button>
                      )}
                      <button
                        type="button"
                        className="btn btn--ghost btn--sm"
                        onClick={() => handleDeleteSubmission(activeSubmission.id)}
                        title="Delete submission"
                      >
                        🗑️
                      </button>
                    </div>
                  )}
                </div>

                {isLecturer && showCodePreview && activeSubmission.extracted_content && (
                  <div className="report-section">
                    <h3>Submitted Source Excerpt</h3>
                    <pre className="code-preview-block">{activeSubmission.extracted_content}</pre>
                  </div>
                )}

                {activeSubmission.design_metrics?.strengths?.length > 0 && (
                  <div className="report-section report-section--preserve">
                    <h3>Key Strengths</h3>
                    <ul>
                      {activeSubmission.design_metrics.strengths.map((item, i) => (
                        <li key={i} dir="auto">
                          {item}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {activeSubmission.design_metrics?.improvements?.length > 0 && (
                  <div className="report-section report-section--improve">
                    <h3>Recommended Improvements</h3>
                    <ul>
                      {activeSubmission.design_metrics.improvements.map((item, i) => (
                        <li key={i} dir="auto">
                          {item}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <div className="report-section">
                  <h3>Individual AI Review & Assignment Peer Comparison</h3>
                  <div className="report-section__content" dir="auto">
                    {activeSubmission.student_review_md}
                  </div>
                </div>

                {isLecturer && activeSubmission.lecturer_audit_md && (
                  <div className="report-section">
                    <h3>Lecturer-Only Technical Audit & Rubric Breakdown</h3>
                    <div className="report-section__content" dir="auto">
                      {activeSubmission.lecturer_audit_md}
                    </div>
                  </div>
                )}
              </div>
            )}
          </section>
        </div>
      )}

      {/* Lecturer Create / Edit Assignment Modal */}
      {isLecturer && assignmentModalOpen && (
        <div className="modal-backdrop" onClick={() => setAssignmentModalOpen(false)}>
          <div
            className="modal-card modal-card--wide card"
            onClick={(e) => e.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-labelledby="assignment-modal-title"
          >
            <div className="card__header">
              <div>
                <h2 id="assignment-modal-title">
                  {editingAssignment ? 'Edit Assignment & Deadline' : 'Create New Assignment'}
                </h2>
                <p className="muted">
                  Students can only submit solutions to open assignments before the configured deadline.
                </p>
              </div>
              <button
                type="button"
                className="notice__close"
                onClick={() => setAssignmentModalOpen(false)}
                aria-label="Close"
              >
                ✕
              </button>
            </div>

            <form className="modal-form" onSubmit={handleSaveAssignment}>
              <label className="field">
                <span>
                  Assignment Title <span className="required">*</span>
                </span>
                <input
                  type="text"
                  placeholder="e.g., Homework 1: Dynamic Programming"
                  value={formTitle}
                  onChange={(e) => setFormTitle(e.target.value)}
                  maxLength={200}
                  autoFocus
                  required
                  dir="auto"
                />
              </label>

              <label className="field">
                <span>
                  Submission Deadline (Due Date & Time) <span className="required">*</span>
                </span>
                <input
                  type="datetime-local"
                  value={formDueDate}
                  onChange={(e) => setFormDueDate(e.target.value)}
                  required
                />
              </label>

              <label className="field">
                <span>
                  Instructions & Grading Rubric <span className="optional">(optional — visible to students & used by AI grader)</span>
                </span>
                <textarea
                  className="textarea-input"
                  rows={5}
                  placeholder="Describe the problem requirements, expected OOP design patterns, edge cases, and grading criteria…"
                  value={formDescription}
                  onChange={(e) => setFormDescription(e.target.value)}
                  dir="auto"
                />
              </label>

              <div className="modal-actions">
                <div />
                <div className="modal-actions__right">
                  <button
                    type="button"
                    className="btn btn--ghost"
                    onClick={() => setAssignmentModalOpen(false)}
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="btn btn--primary"
                    disabled={busyAction === 'save-assignment'}
                  >
                    {busyAction === 'save-assignment'
                      ? 'Saving…'
                      : editingAssignment
                        ? 'Save Changes'
                        : 'Publish Assignment'}
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
