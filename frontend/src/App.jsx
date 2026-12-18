import { useEffect, useState } from 'react'

const emptyDashboard = {
  incident_count: 0, open_incidents: 0, unassigned_incidents: 0,
  status_distribution: {}, priority_distribution: {}, sla: { at_risk_milestones: 0, breached_milestones: 0 },
  responder_workload: [], recent_activity: [],
}

export default function App() {
  const [data, setData] = useState(null)
  const [state, setState] = useState('loading')

  useEffect(() => {
    let active = true
    fetch('/api/dashboard/', { credentials: 'same-origin' })
      .then((response) => {
        if (response.status === 401 || response.status === 403) throw Object.assign(new Error('unauthorized'), { unauthorized: true })
        if (!response.ok) throw new Error('dashboard request failed')
        return response.json()
      })
      .then((body) => { if (active) { setData(body); setState('ready') } })
      .catch((error) => { if (active) setState(error.unauthorized ? 'unauthorized' : 'error') })
    return () => { active = false }
  }, [])

  if (state === 'loading') return <main className="dashboard"><p role="status">Loading dashboard…</p></main>
  if (state === 'unauthorized') return <main className="dashboard"><h1>Sign in required</h1><p role="alert">Your session has expired or authentication is required. Sign in through the application's supported authentication mechanism to continue.</p><p className="auth-note">This frontend does not currently provide a sign-in page.</p></main>
  if (state === 'error') return <main className="dashboard"><h1>Dashboard unavailable</h1><p role="alert">We could not load dashboard data. Please try again.</p><button onClick={() => window.location.reload()}>Retry</button></main>

  const dashboard = { ...emptyDashboard, ...data }
  const employee = data.role === 'EMPLOYEE'
  const isEmpty = dashboard.incident_count === 0
  return <main className="dashboard">
    <header><span className="eyebrow">OPSDESK · IT OPERATIONS</span><h1>Incident dashboard</h1><p>Overview of incidents visible to your account.</p></header>
    {isEmpty ? <p className="empty" role="status">No incidents to display yet.</p> : null}
    <section className="metric-grid" aria-label="Incident summary">
      <Metric label="Open incidents" value={dashboard.open_incidents}/><Metric label="Unassigned" value={dashboard.unassigned_incidents}/>
      <Metric label="SLA at-risk milestones" value={dashboard.sla.at_risk_milestones}/><Metric label="SLA breached milestones" value={dashboard.sla.breached_milestones}/>
    </section>
    <section className="panel-grid"><Distribution title="By status" values={dashboard.status_distribution}/><Distribution title="By priority" values={dashboard.priority_distribution}/></section>
    {!employee && <section className="panel"><h2>Responder workload</h2>{dashboard.responder_workload.length ? <ul>{dashboard.responder_workload.map((person) => <li key={person.id}>{person.username}<strong>{person.open_incidents} open</strong></li>)}</ul> : <p>No active responders.</p>}</section>}
    <section className="panel"><h2>Recent activity</h2>{dashboard.recent_activity.length ? <ul>{dashboard.recent_activity.map((event) => <li key={event.id}><span><strong>{event.incident_reference}</strong> · {event.action.replaceAll('_', ' ')} · {event.actor}</span><time>{new Date(event.created_at).toLocaleString()}</time></li>)}</ul> : <p>No recent activity.</p>}</section>
  </main>
}

function Metric({ label, value }) { return <article className="metric"><span>{label}</span><strong>{value ?? 0}</strong></article> }
function Distribution({ title, values }) { return <section className="panel"><h2>{title}</h2><ul>{Object.entries(values).map(([key, value]) => <li key={key}>{key.replaceAll('_', ' ')}<strong>{value}</strong></li>)}</ul></section> }
