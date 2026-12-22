import { useEffect, useState } from 'react'
import UserManagement from './UserManagement.jsx'

const emptyDashboard = {
  incident_count: 0, open_incidents: 0, unassigned_incidents: 0,
  status_distribution: {}, priority_distribution: {}, sla: { at_risk_milestones: 0, breached_milestones: 0 },
  responder_workload: [], recent_activity: [],
}

const PRIORITIES = ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
const STATUS_TRANSITIONS = {
  NEW: ['TRIAGED'],
  TRIAGED: ['IN_PROGRESS'],
  IN_PROGRESS: ['WAITING', 'RESOLVED'],
  WAITING: ['IN_PROGRESS', 'RESOLVED'],
  RESOLVED: ['CLOSED', 'IN_PROGRESS'],
  CLOSED: ['IN_PROGRESS'],
}
const MANAGEMENT_ROLES = ['RESPONDER', 'TEAM_LEAD', 'ADMINISTRATOR']

export default function App() {
  const [data, setData] = useState(null)
  const [user, setUser] = useState(null)
  const [csrfToken, setCsrfToken] = useState('')
  const [state, setState] = useState('bootstrapping')
  const [authError, setAuthError] = useState('')
  const [authMode, setAuthMode] = useState('login')
  const [page, setPage] = useState('dashboard')
  const [incidents, setIncidents] = useState([])
  const [incidentState, setIncidentState] = useState('idle')
  const [incidentError, setIncidentError] = useState('')
  const [incidentReload, setIncidentReload] = useState(0)
  const [search, setSearch] = useState('')
  const [formValues, setFormValues] = useState({ title: '', description: '', category: '', affected_service: '' })
  const [formErrors, setFormErrors] = useState({})
  const [createMessage, setCreateMessage] = useState('')
  const [creating, setCreating] = useState(false)
  const [selectedIncidentId, setSelectedIncidentId] = useState(null)
  const [incidentDetail, setIncidentDetail] = useState(null)
  const [detailState, setDetailState] = useState('idle')
  const [detailError, setDetailError] = useState('')
  const [activity, setActivity] = useState([])
  const [activityState, setActivityState] = useState('idle')
  const [activityError, setActivityError] = useState('')
  const [sla, setSla] = useState(null)
  const [slaState, setSlaState] = useState('idle')
  const [slaError, setSlaError] = useState('')
  const [detailReload, setDetailReload] = useState(0)
  const [comments, setComments] = useState([])
  const [commentsState, setCommentsState] = useState('idle')
  const [commentsLoadError, setCommentsLoadError] = useState('')
  const [commentsReload, setCommentsReload] = useState(0)
  const [commentBody, setCommentBody] = useState('')
  const [commentError, setCommentError] = useState('')
  const [commentSuccess, setCommentSuccess] = useState('')
  const [commentSubmitting, setCommentSubmitting] = useState(false)
  const [statusSelection, setStatusSelection] = useState('')
  const [prioritySelection, setPrioritySelection] = useState('')
  const [assignmentSelection, setAssignmentSelection] = useState('__unchanged__')
  const [workflowPending, setWorkflowPending] = useState('')
  const [workflowFeedback, setWorkflowFeedback] = useState(null)

  useEffect(() => {
    let active = true
    fetch('/api/auth/csrf/', { credentials: 'same-origin' })
      .then((response) => {
        if (!response.ok) throw new Error('Could not initialize CSRF protection.')
        return response.json()
      })
      .then(({ csrfToken: token }) => {
        if (!active) return
        setCsrfToken(token)
        return fetch('/api/auth/me/', { credentials: 'same-origin' })
      })
      .then(async (response) => {
        if (!active || !response) return
        if (response.status === 401) { setState('login'); return }
        if (!response.ok) throw new Error('Could not check the current session.')
        const currentUser = await response.json()
        setUser(currentUser)
        setState('dashboard-loading')
      })
      .catch(() => { if (active) setState('bootstrap-error') })
    return () => { active = false }
  }, [])

  useEffect(() => {
    if (state !== 'dashboard-loading') return undefined
    let active = true
    fetch('/api/dashboard/', { credentials: 'same-origin' })
      .then((response) => {
        if (response.status === 401) { setUser(null); setState('login'); throw new Error('session-expired') }
        if (!response.ok) throw new Error('dashboard request failed')
        return response.json()
      })
      .then((body) => { if (active) { setData(body); setState('ready') } })
      .catch((error) => { if (active && error.message !== 'session-expired') setState('dashboard-error') })
    return () => { active = false }
  }, [state])

  useEffect(() => {
    if (state !== 'ready' || page !== 'incidents') return undefined
    let active = true
    setIncidentState('loading')
    setIncidentError('')
    fetch('/api/incidents/', { credentials: 'same-origin' })
      .then(async (response) => {
        if (response.status === 401) {
          if (active) {
            setUser(null)
            setData(null)
            setAuthError('Your session has expired. Sign in again to continue.')
            setState('login')
          }
          return null
        }
        if (!response.ok) throw new Error('We could not load incidents. Please retry.')
        const body = await response.json()
        if (!Array.isArray(body)) throw new Error('The incident list response was not in the expected format.')
        return body
      })
      .then((body) => {
        if (active && body) {
          setIncidents(body)
          setIncidentState('ready')
        }
      })
      .catch(() => {
        if (active) {
          setIncidentError('We could not load incidents. Check your connection and try again.')
          setIncidentState('error')
        }
      })
    return () => { active = false }
  }, [state, page, incidentReload])

  useEffect(() => {
    if (state !== 'ready' || page !== 'detail' || selectedIncidentId === null) return undefined
    let active = true
    setIncidentDetail(null)
    setDetailState('loading')
    setDetailError('')
    setActivity([])
    setActivityState('loading')
    setActivityError('')
    setSla(null)
    setSlaState('loading')
    setSlaError('')

    const handleRequestError = (error, setResourceState, setResourceError, unavailableMessage) => {
      if (!active) return
      if (error.status === 401) {
        setUser(null)
        setData(null)
        setAuthError('Your session has expired. Sign in again to continue.')
        setState('login')
        return
      }
      setResourceError(error.status
        ? (error.message || unavailableMessage)
        : 'Could not reach OpsDesk. Check your connection and try again.')
      setResourceState('error')
    }

    getApiJson(`/api/incidents/${selectedIncidentId}/`)
      .then((body) => {
        if (!active) return
        setIncidentDetail(body)
        setStatusSelection(body.status)
        setPrioritySelection(body.priority)
        setAssignmentSelection('__unchanged__')
        setDetailState('ready')
      })
      .catch((error) => handleRequestError(error, setDetailState, setDetailError, 'Could not load incident details.'))

    getApiJson(`/api/incidents/${selectedIncidentId}/activity/`)
      .then((body) => {
        if (!Array.isArray(body)) throw new Error('Activity history was not in the expected format.')
        if (active) { setActivity(body); setActivityState('ready') }
      })
      .catch((error) => handleRequestError(error, setActivityState, setActivityError, 'Could not load activity history.'))

    getApiJson(`/api/incidents/${selectedIncidentId}/sla/`)
      .then((body) => {
        if (!body || typeof body !== 'object') throw new Error('SLA information is unavailable for this incident.')
        if (active) { setSla(body); setSlaState('ready') }
      })
      .catch((error) => handleRequestError(error, setSlaState, setSlaError, 'Could not load SLA information.'))

    return () => { active = false }
  }, [state, page, selectedIncidentId, detailReload])

  useEffect(() => {
    if (state !== 'ready' || page !== 'detail' || selectedIncidentId === null) return undefined
    let active = true
    setCommentsState('loading')
    setCommentsLoadError('')
    getApiJson(`/api/incidents/${selectedIncidentId}/comments/`)
      .then((body) => {
        if (!Array.isArray(body)) throw new Error('Comments were not in the expected format.')
        if (active) { setComments(body); setCommentsState('ready') }
      })
      .catch((error) => {
        if (!active) return
        if (error.status === 401) {
          setUser(null)
          setData(null)
          setAuthError('Your session has expired. Sign in again to continue.')
          setState('login')
          return
        }
        setCommentsLoadError(error.status
          ? (error.message || 'Could not load comments. Please retry.')
          : 'Could not reach OpsDesk. Check your connection and try again.')
        setCommentsState('error')
      })
    return () => { active = false }
  }, [state, page, selectedIncidentId, commentsReload])

  useEffect(() => {
    setCommentBody('')
    setCommentError('')
    setCommentSuccess('')
  }, [selectedIncidentId])

  async function handleLogin(event) {
    event.preventDefault()
    setAuthError('')
    const form = new FormData(event.currentTarget)
    setState('signing-in')
    try {
      const response = await fetch('/api/auth/login/', {
        method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ username: form.get('username'), password: form.get('password') }),
      })
      const result = await response.json()
      if (!response.ok) {
        setAuthError(response.status === 401 ? 'Invalid username or password.' : result.detail || 'Sign in failed. Please try again.')
        setState('login')
        return
      }
      setUser(result.user)
      setCsrfToken(result.csrfToken)
      setData(null)
      setState('dashboard-loading')
    } catch {
      setAuthError('Could not reach OpsDesk. Check your connection and try again.')
      setState('login')
    }
  }


  async function handleRegister(event) {
    event.preventDefault()
    setAuthError('')
    const form = new FormData(event.currentTarget)
    const password = form.get('password')

    if (password !== form.get('confirmPassword')) {
      setAuthError('Passwords do not match.')
      return
    }

    setState('signing-up')
    try {
      const response = await fetch('/api/auth/register/', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {
          'Content-Type': 'application/json',
          'X-CSRFToken': csrfToken,
        },
        body: JSON.stringify({
          username: form.get('username'),
          email: form.get('email'),
          password,
        }),
      })
      const result = await response.json()

      if (!response.ok) {
        const details = Object.values(result).flat().join(' ')
        setAuthError(result.detail || details || 'Registration failed. Please try again.')
        setState('login')
        return
      }

      setUser(result.user)
      setCsrfToken(result.csrfToken)
      setData(null)
      setState('dashboard-loading')
    } catch {
      setAuthError('Could not reach OpsDesk. Check your connection and try again.')
      setState('login')
    }
  }

  async function handleLogout() {
    setAuthError('')
    try {
      const response = await fetch('/api/auth/logout/', {
        method: 'POST', credentials: 'same-origin', headers: { 'X-CSRFToken': csrfToken },
      })
      if (!response.ok) {
        setAuthError('Sign out failed. Your session may still be active; please retry.')
        return
      }
      setUser(null)
      setData(null)
      setState('login')
    } catch {
      setAuthError('Could not reach OpsDesk to sign out. Your session may still be active; please retry.')
    }
  }

  function updateFormValue(event) {
    const { name, value } = event.target
    setFormValues((current) => ({ ...current, [name]: value }))
    setFormErrors((current) => ({ ...current, [name]: undefined, non_field_errors: undefined }))
    setCreateMessage('')
  }

  async function handleCreateIncident(event) {
    event.preventDefault()
    setCreateMessage('')
    const errors = {}
    for (const field of ['title', 'description', 'category']) {
      if (!formValues[field].trim()) errors[field] = 'This field is required.'
    }
    if (Object.keys(errors).length) {
      setFormErrors(errors)
      return
    }

    setFormErrors({})
    setCreating(true)
    try {
      const response = await fetch('/api/incidents/', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({
          title: formValues.title.trim(),
          description: formValues.description.trim(),
          category: formValues.category.trim(),
          affected_service: formValues.affected_service.trim(),
        }),
      })
      let result = {}
      try { result = await response.json() } catch { /* Keep a useful generic message for non-JSON errors. */ }
      if (response.status === 401) {
        setUser(null)
        setData(null)
        setAuthError('Your session has expired. Sign in again to continue.')
        setState('login')
        return
      }
      if (!response.ok) {
        const errorsByField = {}
        for (const [field, message] of Object.entries(result)) {
          const text = Array.isArray(message) ? message.join(' ') : typeof message === 'string' ? message : JSON.stringify(message)
          errorsByField[field === 'detail' || field === 'non_field_errors' ? 'non_field_errors' : field] = text
        }
        setFormErrors(Object.keys(errorsByField).length ? errorsByField : { non_field_errors: 'Incident could not be created. Please try again.' })
        return
      }
      setFormValues({ title: '', description: '', category: '', affected_service: '' })
      setFormErrors({})
      setCreateMessage(`Incident ${result.reference} created successfully.`)
      setIncidentReload((current) => current + 1)
    } catch {
      setFormErrors({ non_field_errors: 'Could not reach OpsDesk. Your form values have been kept; please try again.' })
    } finally {
      setCreating(false)
    }
  }

  async function handleWorkflowUpdate(kind, value) {
    if (workflowPending || selectedIncidentId === null) return
    setWorkflowPending(kind)
    setWorkflowFeedback(null)
    const endpoint = kind === 'status' ? 'status' : kind === 'priority' ? 'priority' : 'assignment'
    const body = kind === 'status'
      ? { status: value }
      : kind === 'priority'
        ? { priority: value }
        : { assigned_responder: value === '' ? null : Number(value) }
    try {
      await getApiJson(`/api/incidents/${selectedIncidentId}/${endpoint}/`, {
        method: 'PATCH',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify(body),
      })
      setWorkflowFeedback({ type: 'success', message: 'Incident updated successfully.' })
      setDetailReload((current) => current + 1)
      setIncidentReload((current) => current + 1)
    } catch (error) {
      if (error.status === 401) {
        setUser(null)
        setData(null)
        setAuthError('Your session has expired. Sign in again to continue.')
        setState('login')
      } else {
        const message = error.status
          ? error.message
          : 'Could not reach OpsDesk. Your changes were not saved; please retry.'
        setWorkflowFeedback({ type: 'error', message })
      }
    } finally {
      setWorkflowPending('')
    }
  }

  async function handleCommentSubmit(event) {
    event.preventDefault()
    if (commentSubmitting || selectedIncidentId === null) return
    setCommentError('')
    setCommentSuccess('')
    const body = commentBody.trim()
    if (!body) {
      setCommentError('A comment cannot be blank.')
      return
    }

    setCommentSubmitting(true)
    try {
      await getApiJson(`/api/incidents/${selectedIncidentId}/comments/`, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken },
        body: JSON.stringify({ body }),
      })
      setCommentBody('')
      setCommentSuccess('Comment posted.')
      setCommentsReload((current) => current + 1)
      setDetailReload((current) => current + 1)
    } catch (error) {
      if (error.status === 401) {
        setUser(null)
        setData(null)
        setAuthError('Your session has expired. Sign in again to continue.')
        setState('login')
      } else {
        setCommentError(error.status
          ? (error.message || 'Comment could not be posted. Please try again.')
          : 'Could not reach OpsDesk. Your comment was not posted; the text has been kept.')
      }
    } finally {
      setCommentSubmitting(false)
    }
  }

  if (state === 'bootstrapping') return <main className="dashboard"><p role="status">Checking your session…</p></main>
  if (state === 'bootstrap-error') return <main className="dashboard"><h1>Authentication unavailable</h1><p role="alert">Could not initialize secure sign in. Check your connection and reload.</p></main>
  if (state === 'login' || state === 'signing-in' || state === 'signing-up') return <main className="dashboard auth-page"><section className="auth-card">
    <span className="eyebrow">OPSDESK · IT OPERATIONS</span>
    <h1>{authMode === 'login' ? 'Sign in' : 'Create your account'}</h1>
    <p>{authMode === 'login' ? 'Use your OpsDesk account to continue.' : 'Register to start reporting and tracking incidents.'}</p>
    {authMode === 'login' ? <form onSubmit={handleLogin}>
      <label htmlFor="username">Username</label>
      <input id="username" name="username" autoComplete="username" required disabled={state === 'signing-in'} />
      <label htmlFor="password">Password</label>
      <input id="password" name="password" type="password" autoComplete="current-password" required disabled={state === 'signing-in'} />
      {authError && <p role="alert">{authError}</p>}
      <button type="submit" disabled={state === 'signing-in'}>{state === 'signing-in' ? 'Signing in…' : 'Sign in'}</button>
    </form> : <form onSubmit={handleRegister}>
      <label htmlFor="register-username">Username</label>
      <input id="register-username" name="username" autoComplete="username" required disabled={state === 'signing-up'} />
      <label htmlFor="register-email">Email</label>
      <input id="register-email" name="email" type="email" autoComplete="email" required disabled={state === 'signing-up'} />
      <label htmlFor="register-password">Password</label>
      <input id="register-password" name="password" type="password" autoComplete="new-password" required disabled={state === 'signing-up'} />
      <label htmlFor="confirm-password">Confirm password</label>
      <input id="confirm-password" name="confirmPassword" type="password" autoComplete="new-password" required disabled={state === 'signing-up'} />
      {authError && <p role="alert">{authError}</p>}
      <button type="submit" disabled={state === 'signing-up'}>{state === 'signing-up' ? 'Creating account…' : 'Create account'}</button>
    </form>}
    <button type="button" className="auth-switch" onClick={() => { setAuthMode(authMode === 'login' ? 'register' : 'login'); setAuthError('') }}>
      {authMode === 'login' ? 'New to OpsDesk? Create an account' : 'Already have an account? Sign in'}
    </button>
  </section></main>
  if (state === 'dashboard-loading') return <main className="dashboard"><p role="status">Loading dashboard…</p></main>
  if (state === 'dashboard-error') return <main className="dashboard"><h1>Dashboard unavailable</h1><p role="alert">We could not load dashboard data. Please try again.</p><button onClick={() => setState('dashboard-loading')}>Retry</button></main>

  const dashboard = { ...emptyDashboard, ...data }
  const employee = data.role === 'EMPLOYEE'
  const isEmpty = dashboard.incident_count === 0
  return <main className="dashboard">
    <header className="dashboard-header"><div><span className="eyebrow">OPSDESK · IT OPERATIONS</span><h1>{page === 'dashboard' ? 'Incident dashboard' : page === 'detail' ? 'Incident details' : page === 'users' ? 'User management' : 'Incidents'}</h1><p>Signed in as {user?.first_name || user?.username} · {user?.role}</p></div><button type="button" onClick={handleLogout}>Sign out</button></header>
    <nav className="app-nav" aria-label="Main navigation">
      <button type="button" aria-current={page === 'dashboard' ? 'page' : undefined} onClick={() => setPage('dashboard')}>Dashboard</button>
      <button type="button" aria-current={page === 'incidents' || page === 'detail' ? 'page' : undefined} onClick={() => setPage('incidents')}>Incidents</button>
      {user?.role === 'ADMINISTRATOR' && <button type="button" aria-current={page === 'users' ? 'page' : undefined} onClick={() => setPage('users')}>Users</button>}
    </nav>
    {authError && <p className="auth-error" role="alert">{authError}</p>}
    {page === 'dashboard' ? <>
      {isEmpty ? <p className="empty" role="status">No incidents to display yet.</p> : null}
      <section className="metric-grid" aria-label="Incident summary">
        <Metric label="Open incidents" value={dashboard.open_incidents}/><Metric label="Unassigned" value={dashboard.unassigned_incidents}/>
        <Metric label="SLA at-risk milestones" value={dashboard.sla.at_risk_milestones}/><Metric label="SLA breached milestones" value={dashboard.sla.breached_milestones}/>
      </section>
      <section className="panel-grid"><Distribution title="By status" values={dashboard.status_distribution}/><Distribution title="By priority" values={dashboard.priority_distribution}/></section>
      {!employee && <section className="panel"><h2>Responder workload</h2>{dashboard.responder_workload.length ? <ul>{dashboard.responder_workload.map((person) => <li key={person.id}>{person.username}<strong>{person.open_incidents} open</strong></li>)}</ul> : <p>No active responders.</p>}</section>}
      <section className="panel"><h2>Recent activity</h2>{dashboard.recent_activity.length ? <ul>{dashboard.recent_activity.map((event) => <li key={event.id}><span><strong>{event.incident_reference}</strong> · {event.action.replaceAll('_', ' ')} · {event.actor}</span><time>{new Date(event.created_at).toLocaleString()}</time></li>)}</ul> : <p>No recent activity.</p>}</section>
    </> : page === 'users' ? (user?.role === 'ADMINISTRATOR'
      ? <UserManagement csrfToken={csrfToken} currentUserId={user.id} onSessionExpired={() => { setUser(null); setData(null); setAuthError('Your session has expired. Sign in again to continue.'); setState('login') }} />
      : <section className="panel"><p role="alert">You do not have permission to manage users.</p></section>) : page === 'detail' ? <>
      <button type="button" className="back-button" onClick={() => setPage('incidents')}>Back to incidents</button>
      {detailState === 'loading' && <p role="status">Loading incident details…</p>}
      {detailState === 'error' && <section className="panel"><p role="alert">{detailError}</p><button type="button" onClick={() => setDetailReload((current) => current + 1)}>Retry incident details</button></section>}
      {detailState === 'ready' && incidentDetail && <IncidentDetailPanel incident={incidentDetail} />}
      <section className="panel comments-panel" aria-labelledby="comments-heading">
        <h2 id="comments-heading">Public comments</h2>
        {commentSuccess && <p className="success-message" role="status">{commentSuccess}</p>}
        {commentsState === 'loading' && <p role="status">Loading comments…</p>}
        {commentsState === 'error' && <div className="request-error"><p role="alert">{commentsLoadError}</p><button type="button" onClick={() => setCommentsReload((current) => current + 1)}>Retry comments</button></div>}
        {commentsState === 'ready' && comments.length === 0 && <p className="empty" role="status">No public comments yet.</p>}
        {commentsState === 'ready' && comments.length > 0 && <ol className="comments-list">{comments.map((comment) => <li key={comment.id}>
          <p className="comment-body">{comment.body}</p>
          <div className="comment-meta"><strong>{comment.author}</strong><time dateTime={comment.created_at}>{formatTimestamp(comment.created_at)}</time></div>
        </li>)}</ol>}
        <form className="comment-form" onSubmit={handleCommentSubmit} noValidate>
          <label htmlFor="comment-body">Add a public comment</label>
          <textarea id="comment-body" value={commentBody} onChange={(event) => { setCommentBody(event.target.value); setCommentError(''); setCommentSuccess('') }} rows="4" disabled={commentSubmitting} aria-invalid={Boolean(commentError)} aria-describedby={commentError ? 'comment-error' : undefined} />
          {commentError && <p className="field-error" id="comment-error" role="alert">{commentError}</p>}
          <button type="submit" disabled={commentSubmitting}>{commentSubmitting ? 'Posting comment…' : 'Post comment'}</button>
        </form>
      </section>
      <section className="detail-grid">
        <section className="panel"><h2>Activity history</h2>
          {activityState === 'loading' && <p role="status">Loading activity history…</p>}
          {activityState === 'error' && <><p role="alert">{activityError}</p><button type="button" onClick={() => setDetailReload((current) => current + 1)}>Retry activity history</button></>}
          {activityState === 'ready' && activity.length === 0 && <p className="empty" role="status">No activity has been recorded yet.</p>}
          {activityState === 'ready' && activity.length > 0 && <ol className="activity-timeline">{activity.map((event) => <li key={event.id}><div className="timeline-heading"><strong>{humanize(event.action)}</strong><time dateTime={event.created_at}>{formatTimestamp(event.created_at)}</time></div><p>By {event.actor}</p>{(event.old_value !== null || event.new_value !== null) && <dl className="change-values"><div><dt>Old value</dt><dd>{formatAuditValue(event.old_value)}</dd></div><div><dt>New value</dt><dd>{formatAuditValue(event.new_value)}</dd></div></dl>}</li>)}</ol>}
        </section>
        <section className="panel"><h2>SLA information</h2>
          {slaState === 'loading' && <p role="status">Loading SLA information…</p>}
          {slaState === 'error' && <><p role="alert">{slaError}</p><button type="button" onClick={() => setDetailReload((current) => current + 1)}>Retry SLA information</button></>}
          {slaState === 'ready' && (!sla.response || !sla.resolution) && <p className="empty" role="status">SLA information is unavailable for this incident.</p>}
          {slaState === 'ready' && sla.response && sla.resolution && <SlaPanel sla={sla} />}
        </section>
      </section>
      {detailState === 'ready' && incidentDetail && MANAGEMENT_ROLES.includes(user?.role) && <section className="panel workflow-panel">
        <h2>Manage incident</h2>
        {workflowFeedback && <p className={workflowFeedback.type === 'error' ? 'form-error' : 'success-message'} role={workflowFeedback.type === 'error' ? 'alert' : 'status'}>{workflowFeedback.message}</p>}
        <div className="workflow-grid">
          <form onSubmit={(event) => { event.preventDefault(); handleWorkflowUpdate('status', statusSelection) }}>
            <label htmlFor="workflow-status">Status</label>
            <select id="workflow-status" value={statusSelection} onChange={(event) => setStatusSelection(event.target.value)} disabled={Boolean(workflowPending)}>
              {[incidentDetail.status, ...(STATUS_TRANSITIONS[incidentDetail.status] || [])].map((statusOption) => <option key={statusOption} value={statusOption}>{humanize(statusOption)}</option>)}
            </select>
            <button type="submit" disabled={Boolean(workflowPending) || statusSelection === incidentDetail.status}>{workflowPending === 'status' ? 'Updating…' : 'Update status'}</button>
          </form>
          <form onSubmit={(event) => { event.preventDefault(); handleWorkflowUpdate('priority', prioritySelection) }}>
            <label htmlFor="workflow-priority">Priority</label>
            <select id="workflow-priority" value={prioritySelection} onChange={(event) => setPrioritySelection(event.target.value)} disabled={Boolean(workflowPending)}>
              {PRIORITIES.map((priorityOption) => <option key={priorityOption} value={priorityOption}>{humanize(priorityOption)}</option>)}
            </select>
            <button type="submit" disabled={Boolean(workflowPending) || prioritySelection === incidentDetail.priority}>{workflowPending === 'priority' ? 'Updating…' : 'Update priority'}</button>
          </form>
          <form onSubmit={(event) => { event.preventDefault(); if (assignmentSelection !== '__unchanged__') handleWorkflowUpdate('assignment', assignmentSelection) }}>
            <label htmlFor="workflow-assignment">Assigned responder</label>
            <select id="workflow-assignment" value={assignmentSelection} onChange={(event) => setAssignmentSelection(event.target.value)} disabled={Boolean(workflowPending)}>
              <option value="__unchanged__">Current assignment: {incidentDetail.assigned_responder || 'Unassigned'}</option>
              <option value="">Unassigned</option>
              {(dashboard.responder_workload || []).map((responder) => <option key={responder.id} value={String(responder.id)}>{responder.username}</option>)}
            </select>
            {(dashboard.responder_workload || []).length === 0 && <p className="field-hint">No active Responder options are currently available. You can still unassign this incident.</p>}
            <button type="submit" disabled={Boolean(workflowPending) || assignmentSelection === '__unchanged__'}>{workflowPending === 'assignment' ? 'Updating…' : 'Update assignment'}</button>
          </form>
        </div>
      </section>}
    </> : <section className="incidents-layout" aria-label="Incidents">
      <section className="panel incident-list-panel">
        <div className="section-heading"><div><h2>Incident list</h2><p>Incidents visible to your account.</p></div><button type="button" onClick={() => setIncidentReload((current) => current + 1)} disabled={incidentState === 'loading'}>Refresh</button></div>
        <label className="search-label" htmlFor="incident-search">Search loaded incidents</label>
        <input id="incident-search" className="search-input" type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Reference, title, category…" />
        <p className="field-hint">Search filters incidents already loaded from the API; it does not search the server.</p>
        {incidentState === 'loading' && <p role="status">Loading incidents…</p>}
        {incidentState === 'error' && <div className="request-error"><p role="alert">{incidentError}</p><button type="button" onClick={() => setIncidentReload((current) => current + 1)}>Retry</button></div>}
        {incidentState === 'ready' && incidents.length === 0 && <p className="empty" role="status">No incidents have been reported yet.</p>}
        {incidentState === 'ready' && incidents.length > 0 && filteredIncidents(incidents, search).length === 0 && <p className="empty" role="status">No loaded incidents match your search.</p>}
        {incidentState === 'ready' && filteredIncidents(incidents, search).length > 0 && <ul className="incident-list">{filteredIncidents(incidents, search).map((incident) => <IncidentCard key={incident.id} incident={incident} onOpen={() => { setSelectedIncidentId(incident.id); setPage('detail') }} />)}</ul>}
      </section>
      <section className="panel create-incident-panel">
        <h2>Create an incident</h2>
        {createMessage && <p className="success-message" role="status">{createMessage}</p>}
        {formErrors.non_field_errors && <p className="form-error" role="alert">{formErrors.non_field_errors}</p>}
        <form className="incident-form" onSubmit={handleCreateIncident} noValidate>
          <IncidentField label="Title" name="title" value={formValues.title} onChange={updateFormValue} error={formErrors.title} required />
          <IncidentField label="Description" name="description" value={formValues.description} onChange={updateFormValue} error={formErrors.description} required multiline />
          <IncidentField label="Category" name="category" value={formValues.category} onChange={updateFormValue} error={formErrors.category} required />
          <IncidentField label="Affected service (optional)" name="affected_service" value={formValues.affected_service} onChange={updateFormValue} error={formErrors.affected_service} />
          <button type="submit" disabled={creating}>{creating ? 'Creating incident…' : 'Create incident'}</button>
        </form>
      </section>
    </section>}
  </main>
}

function Metric({ label, value }) { return <article className="metric"><span>{label}</span><strong>{value ?? 0}</strong></article> }
function Distribution({ title, values }) { return <section className="panel"><h2>{title}</h2><ul>{Object.entries(values).map(([key, value]) => <li key={key}>{key.replaceAll('_', ' ')}<strong>{value}</strong></li>)}</ul></section> }

function filteredIncidents(incidents, search) {
  const needle = search.trim().toLocaleLowerCase()
  if (!needle) return incidents
  return incidents.filter((incident) => [
    incident.reference, incident.title, incident.category, incident.affected_service,
    incident.priority, incident.status, incident.reporter, incident.assigned_responder,
  ].some((value) => String(value ?? '').toLocaleLowerCase().includes(needle)))
}

function IncidentCard({ incident, onOpen }) {
  return <li className="incident-card">
    <div className="incident-card-heading"><div><span className="incident-reference">{incident.reference}</span><h3>{incident.title}</h3></div><span className={`status-badge status-${String(incident.status).toLowerCase().replaceAll('_', '-')}`}>{incident.status.replaceAll('_', ' ')}</span></div>
    <dl className="incident-facts">
      <div><dt>Category</dt><dd>{incident.category}</dd></div>
      <div><dt>Priority</dt><dd>{incident.priority}</dd></div>
      <div><dt>Reporter</dt><dd>{incident.reporter}</dd></div>
      <div><dt>Assigned responder</dt><dd>{incident.assigned_responder || 'Unassigned'}</dd></div>
      {incident.created_at && <div><dt>Created</dt><dd><time dateTime={incident.created_at}>{new Date(incident.created_at).toLocaleString()}</time></dd></div>}
      {incident.affected_service && <div><dt>Affected service</dt><dd>{incident.affected_service}</dd></div>}
    </dl>
    <button type="button" className="text-button" onClick={onOpen} aria-label={`Open ${incident.reference}`}>View details</button>
  </li>
}

function IncidentField({ label, name, value, onChange, error, required = false, multiline = false }) {
  const id = `incident-${name}`
  const describedBy = error ? `${id}-error` : undefined
  const props = { id, name, value, onChange, required, 'aria-invalid': Boolean(error), 'aria-describedby': describedBy }
  return <div className="form-field">
    <label htmlFor={id}>{label}</label>
    {multiline ? <textarea {...props} rows="5" /> : <input {...props} />}
    {error && <p className="field-error" id={describedBy} role="alert">{error}</p>}
  </div>
}

function IncidentDetailPanel({ incident }) {
  return <section className="panel incident-detail-panel" aria-label="Incident details">
    <div className="incident-card-heading"><div><span className="incident-reference">{incident.reference}</span><h2>{incident.title}</h2></div><span className={`status-badge status-${String(incident.status).toLowerCase().replaceAll('_', '-')}`}>{humanize(incident.status)}</span></div>
    <p className="incident-description">{incident.description}</p>
    <dl className="incident-facts detail-facts">
      <div><dt>Category</dt><dd>{incident.category}</dd></div>
      <div><dt>Affected service</dt><dd>{incident.affected_service || 'Not specified'}</dd></div>
      <div><dt>Priority</dt><dd>{humanize(incident.priority)}</dd></div>
      <div><dt>Reporter</dt><dd>{incident.reporter}</dd></div>
      <div><dt>Assigned responder</dt><dd>{incident.assigned_responder || 'Unassigned'}</dd></div>
      <div><dt>Created</dt><dd><time dateTime={incident.created_at}>{formatTimestamp(incident.created_at)}</time></dd></div>
      <div><dt>Last updated</dt><dd><time dateTime={incident.updated_at}>{formatTimestamp(incident.updated_at)}</time></dd></div>
    </dl>
  </section>
}

function SlaPanel({ sla }) {
  return <div className="sla-content">
    <p className="sla-priority">Current priority: <strong>{humanize(sla.priority)}</strong></p>
    <div className="sla-milestones">
      <SlaMilestone title="Response" milestone={sla.response} />
      <SlaMilestone title="Resolution" milestone={sla.resolution} />
    </div>
    <h3>Target history</h3>
    {Array.isArray(sla.history) && sla.history.length > 0
      ? <ol className="sla-history">{sla.history.map((revision) => <li key={revision.id}>
        <div className="timeline-heading"><strong>{humanize(revision.kind)}</strong><time dateTime={revision.created_at}>{formatTimestamp(revision.created_at)}</time></div>
        <p>Recorded by {revision.actor}</p>
        {revision.old_priority && <p>Priority: {humanize(revision.old_priority)} → {humanize(revision.new_priority)}</p>}
        <Snapshot title="Previous targets" snapshot={revision.old_targets} />
        <Snapshot title="New targets" snapshot={revision.new_targets} />
      </li>)}</ol>
      : <p>No target revisions are available.</p>}
  </div>
}

function SlaMilestone({ title, milestone }) {
  return <article className="sla-milestone">
    <h3>{title} milestone</h3>
    <p className={`sla-state sla-state-${String(milestone.state || 'unknown').toLowerCase().replaceAll('_', '-')}`}>{humanize(milestone.state || 'Unavailable')}</p>
    <dl className="sla-facts">
      <div><dt>Target</dt><dd>{formatDuration(milestone.target_seconds)}</dd></div>
      <div><dt>Deadline</dt><dd>{formatTimestamp(milestone.deadline)}</dd></div>
      {milestone.completed_at && <div><dt>Completed</dt><dd>{formatTimestamp(milestone.completed_at)}</dd></div>}
      {milestone.breached_at && <div><dt>Breached at</dt><dd>{formatTimestamp(milestone.breached_at)}</dd></div>}
    </dl>
  </article>
}

function Snapshot({ title, snapshot }) {
  if (!snapshot) return null
  return <details className="target-snapshot"><summary>{title}</summary>
    <dl className="sla-facts">{Object.entries(snapshot).map(([kind, target]) => <div key={kind}>
      <dt>{humanize(kind)}</dt>
      <dd>{target && typeof target === 'object'
        ? `${formatDuration(target.target_seconds)} target${target.deadline ? ` · deadline ${formatTimestamp(target.deadline)}` : ''}`
        : formatAuditValue(target)}</dd>
    </div>)}</dl>
  </details>
}

async function getApiJson(path, options = {}) {
  const response = await fetch(path, { credentials: 'same-origin', ...options })
  let body = {}
  try { body = await response.json() } catch { /* Non-JSON errors use a generic message. */ }
  if (response.status === 401) throw Object.assign(new Error('Your session has expired. Sign in again to continue.'), { status: 401 })
  if (!response.ok) {
    const message = typeof body.detail === 'string'
      ? body.detail
      : Object.values(body).flatMap((value) => Array.isArray(value) ? value : [value]).find((value) => typeof value === 'string')
    throw Object.assign(new Error(message || ''), { status: response.status })
  }
  return body
}

function humanize(value) {
  return String(value ?? '').replaceAll('_', ' ').toLocaleLowerCase().replace(/\b\w/g, (letter) => letter.toLocaleUpperCase())
}

function formatTimestamp(value) {
  if (!value) return 'Not recorded'
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? String(value) : date.toLocaleString()
}

function formatDuration(seconds) {
  if (seconds === null || seconds === undefined || !Number.isFinite(Number(seconds))) return 'Unavailable'
  const value = Number(seconds)
  if (value % 86400 === 0) return `${value / 86400} day${value === 86400 ? '' : 's'}`
  if (value % 3600 === 0) return `${value / 3600} hour${value === 3600 ? '' : 's'}`
  if (value % 60 === 0) return `${value / 60} minute${value === 60 ? '' : 's'}`
  return `${value} seconds`
}

function formatAuditValue(value) {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'string') return humanize(value)
  return JSON.stringify(value)
}
