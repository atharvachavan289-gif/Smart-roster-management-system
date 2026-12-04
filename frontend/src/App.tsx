import { FormEvent, useCallback, useEffect, useMemo, useState } from 'react'
import { API_ROOT, api, patch, post } from './api'

type Row = Record<string, any>
type Roster = { id: number; name: string; start_date: string; end_date: string; status: string; published_at?: string | null }
type Employee = { id: number; employee_code: string; full_name: string; email: string; is_active: boolean }
type Named = { id: number; name: string; is_active?: boolean }
type Assignment = {
  assignment_id: number
  date: string
  start_time: string
  end_time: string
  status: string
  employee: { id: number; code: string; name: string }
  brand: { id: number; name: string }
  process: { id: number; code: string; name: string }
  pods: { id: number; name: string }[]
}
type Group = { id: number; name: string; assignments: Assignment[] }

const nav = [
  { id: 'overview', label: 'Overview', icon: '▦' },
  { id: 'rosters', label: 'Rosters', icon: '▤' },
  { id: 'schedule', label: 'Schedule views', icon: '▦' },
  { id: 'people', label: 'People & pods', icon: '♙' },
  { id: 'resources', label: 'Brands & allocations', icon: '◇' },
  { id: 'rules', label: 'Rules & holidays', icon: '◷' },
  { id: 'conflicts', label: 'Conflicts', icon: '⚑' },
] as const

type Tab = typeof nav[number]['id']
const weekDays = [
  ['Monday', 0], ['Tuesday', 1], ['Wednesday', 2], ['Thursday', 3],
  ['Friday', 4], ['Saturday', 5], ['Sunday', 6],
] as const

function value(form: HTMLFormElement, key: string) {
  return String(new FormData(form).get(key) ?? '').trim()
}
function numberValue(form: HTMLFormElement, key: string) {
  const text = value(form, key)
  return text ? Number(text) : null
}
function shortDate(date?: string) {
  if (!date) return '—'
  return new Date(`${date}T00:00:00`).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}
function timeLabel(time?: string) {
  return time ? time.slice(0, 5) : '—'
}

export default function App() {
  const [tab, setTab] = useState<Tab>('overview')
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null)
  const [loading, setLoading] = useState(false)
  const [summary, setSummary] = useState<Row>({})
  const [employees, setEmployees] = useState<Employee[]>([])
  const [brands, setBrands] = useState<Named[]>([])
  const [processes, setProcesses] = useState<Named[]>([])
  const [pods, setPods] = useState<Named[]>([])
  const [rosters, setRosters] = useState<Roster[]>([])
  const [staffingRules, setStaffingRules] = useState<Row[]>([])
  const [holidays, setHolidays] = useState<Row[]>([])
  const [leaves, setLeaves] = useState<Row[]>([])
  const [availability, setAvailability] = useState<Row[]>([])
  const [calendarEntries, setCalendarEntries] = useState<Row[]>([])
  const [selectedRoster, setSelectedRoster] = useState<number | ''>('')
  const [scheduleMode, setScheduleMode] = useState<'company' | 'pods' | 'brands' | 'processes' | 'employees'>('company')
  const [schedule, setSchedule] = useState<{ assignments?: Assignment[]; groups?: Group[] }>({ assignments: [] })
  const [conflicts, setConflicts] = useState<Row[]>([])
  const [working, setWorking] = useState(false)

  const selectedRosterObject = useMemo(
    () => rosters.find((r) => r.id === Number(selectedRoster)), [rosters, selectedRoster],
  )

  const notify = (type: 'success' | 'error', text: string) => {
    setNotice({ type, text })
    window.setTimeout(() => setNotice(null), 5200)
  }

  const refreshCore = useCallback(async () => {
    setLoading(true)
    try {
      const [e, b, p, pd, rs, rules, hs, ls, av, calendars] = await Promise.all([
        api<Employee[]>('/employees'), api<Named[]>('/brands'), api<Named[]>('/processes'),
        api<Named[]>('/pods'), api<Roster[]>('/rosters'), api<Row[]>('/staffing-rules'),
        api<Row[]>('/public-holidays'), api<Row[]>('/leaves'), api<Row[]>('/availability'), api<Row[]>('/operating-calendar'),
      ])
      setEmployees(e); setBrands(b); setProcesses(p); setPods(pd); setRosters(rs); setStaffingRules(rules); setHolidays(hs); setLeaves(ls); setAvailability(av); setCalendarEntries(calendars)
      setSelectedRoster((current) => {
        if (current && rs.some((r) => r.id === Number(current))) return current
        return rs.length ? rs[0].id : ''
      })
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Unable to load project data.')
    } finally {
      setLoading(false)
    }
  }, [])

  const refreshSummary = useCallback(async (rosterId: number | '' = selectedRoster) => {
    try {
      const suffix = rosterId ? `?roster_id=${rosterId}` : ''
      setSummary(await api<Row>(`/dashboard/summary${suffix}`))
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Unable to load dashboard.')
    }
  }, [selectedRoster])

  const refreshSchedule = useCallback(async () => {
    if (!selectedRoster) { setSchedule({ assignments: [] }); return }
    try {
      const data = await api<{ assignments?: Assignment[]; groups?: Group[] }>(`/rosters/${selectedRoster}/views/${scheduleMode}`)
      setSchedule(data)
    } catch (error) {
      notify('error', error instanceof Error ? error.message : 'Unable to load schedule view.')
    }
  }, [selectedRoster, scheduleMode])

  const refreshConflicts = useCallback(async () => {
    if (!selectedRoster) { setConflicts([]); return }
    try {
      const rows = await api<Row[]>(`/rosters/${selectedRoster}/conflicts`)
      // Superseded records are historical validation results, not current issues.
      setConflicts(rows.filter((row) => row.status !== 'superseded'))
    }
    catch (error) { notify('error', error instanceof Error ? error.message : 'Unable to load conflicts.') }
  }, [selectedRoster])

  useEffect(() => { void refreshCore() }, [refreshCore])
  useEffect(() => { void refreshSummary() }, [refreshSummary, rosters.length])
  useEffect(() => { if (tab === 'schedule') void refreshSchedule() }, [tab, refreshSchedule])
  useEffect(() => { if (tab === 'conflicts') void refreshConflicts() }, [tab, refreshConflicts])

  async function submitAction(event: FormEvent<HTMLFormElement>, action: (form: HTMLFormElement) => Promise<void>) {
    event.preventDefault()
    const form = event.currentTarget
    setWorking(true)
    try {
      await action(form)
      form.reset()
      // Roster generation refreshes its own selected-roster data using the newly
      // created roster ID. Do not run a second refresh with the previous selection.
      if (action !== generateRoster) {
        await refreshCore()
        await refreshSummary()
        notify('success', 'Changes saved successfully.')
      }
    } catch (error) { notify('error', error instanceof Error ? error.message : 'The action failed.') }
    finally { setWorking(false) }
  }

  async function generateRoster(form: HTMLFormElement) {
    const start = value(form, 'start_date')
    const end = value(form, 'end_date')
    const result = await post<Row>('/rosters/generate', {
      name: value(form, 'name') || `Roster ${start}`,
      start_date: start,
      end_date: end,
      created_by: numberValue(form, 'created_by'),
      default_start_time: value(form, 'default_start_time') || '09:00:00',
      default_end_time: value(form, 'default_end_time') || '18:00:00',
      notes: value(form, 'notes') || null,
    })
    setSelectedRoster(result.roster.id)
    setTab('conflicts')
    notify(result.validation?.publish_ready ? 'success' : 'error',
      `Roster generated with ${result.generated_assignments} assignments and ${result.validation?.open_conflicts ?? 0} open conflicts.`)
    await refreshCore()
    setSelectedRoster(result.roster.id)
    // The generation response uses { type } and omits status. Load persisted
    // conflict rows instead; these include conflict_type and status.
    const [savedConflicts] = await Promise.all([
      api<Row[]>(`/rosters/${result.roster.id}/conflicts`),
      refreshSummary(result.roster.id),
    ])
    setConflicts(savedConflicts.filter((row) => row.status !== 'superseded'))
  }

  async function validateSelectedRoster() {
    if (!selectedRoster) return
    setWorking(true)
    try {
      const result = await post<Row>(`/rosters/${selectedRoster}/validate`, {})
      // Validation summary items use { type } and omit status. Reload persisted
      // conflict rows so the UI can show conflict_type, status and resolution actions.
      const savedConflicts = await api<Row[]>(`/rosters/${selectedRoster}/conflicts`)
      setConflicts(savedConflicts.filter((row) => row.status !== 'superseded'))
      notify(result.publish_ready ? 'success' : 'error', `${result.open_conflicts} open issues found. ${result.publish_ready ? 'Roster is ready to publish.' : 'Review the conflict list.'}`)
      await refreshSummary(selectedRoster)
    } catch (error) { notify('error', error instanceof Error ? error.message : 'Validation failed.') }
    finally { setWorking(false) }
  }

  async function publishSelectedRoster() {
    if (!selectedRoster) return
    setWorking(true)
    try {
      const result = await post<Row>(`/rosters/${selectedRoster}/publish`, {})
      notify('success', result.message)
      await refreshCore(); await refreshSummary(selectedRoster)
    } catch (error) { notify('error', error instanceof Error ? error.message : 'Publishing failed.') }
    finally { setWorking(false) }
  }

  async function createEmployee(form: HTMLFormElement) {
    await post('/employees', {
      employee_code: value(form, 'employee_code'), full_name: value(form, 'full_name'), email: value(form, 'email'),
      employment_start_date: value(form, 'employment_start_date') || null,
      max_hours_per_week: numberValue(form, 'max_hours_per_week') ?? 45,
      max_days_per_week: numberValue(form, 'max_days_per_week') ?? 6,
    })
  }

  async function createPod(form: HTMLFormElement) {
    await post('/pods', { name: value(form, 'name'), lead_employee_id: numberValue(form, 'lead_employee_id'), description: value(form, 'description') || null })
  }

  async function createBrand(form: HTMLFormElement) {
    await post('/brands', { name: value(form, 'name'), description: value(form, 'description') || null })
  }

  async function createProcess(form: HTMLFormElement) {
    await post('/processes', { name: value(form, 'name'), code: value(form, 'code'), description: value(form, 'description') || null })
  }

  async function createAllocation(form: HTMLFormElement) {
    const employee_id = numberValue(form, 'employee_id')
    const brand_id = numberValue(form, 'brand_id')
    const process_id = numberValue(form, 'process_id')
    const pod_id = numberValue(form, 'pod_id')
    if (!employee_id || !brand_id || !process_id || !pod_id) throw new Error('Select an employee, brand, process and pod.')
    await post('/allocations/brand-processes', { brand_id, process_id })
    await post('/allocations/employee-processes', { employee_id, process_id })
    await post('/allocations/employee-pods', { employee_id, pod_id, is_active: true })
    await post('/allocations/pod-brand-processes', { pod_id, brand_id, process_id })
    await post('/allocations/employee-brand-processes', { employee_id, brand_id, process_id, is_active: true })
  }

  async function createStaffingRule(form: HTMLFormElement) {
    await post('/staffing-rules', {
      brand_id: numberValue(form, 'brand_id'), process_id: numberValue(form, 'process_id'),
      day_of_week: numberValue(form, 'day_of_week'), minimum_employees: numberValue(form, 'minimum_employees') ?? 1,
      maximum_employees: numberValue(form, 'maximum_employees'), is_active: true,
      is_operating: form.elements.namedItem('is_operating') instanceof HTMLInputElement ? (form.elements.namedItem('is_operating') as HTMLInputElement).checked : true,
      works_on_sundays: (form.elements.namedItem('works_on_sundays') as HTMLInputElement).checked,
      works_on_public_holidays: (form.elements.namedItem('works_on_public_holidays') as HTMLInputElement).checked,
    })
  }

  async function createOperatingCalendarEntry(form: HTMLFormElement) {
    const calendarDate = value(form, 'calendar_date')
    if (!calendarDate) throw new Error('Choose the calendar date.')
    const date = new Date(`${calendarDate}T00:00:00`)
    const dayOfWeek = (date.getDay() + 6) % 7
    const isOperating = (form.elements.namedItem('is_operating') as HTMLInputElement).checked
    await post('/operating-calendar', {
      brand_id: numberValue(form, 'brand_id'), calendar_date: calendarDate, day_of_week: dayOfWeek,
      is_operating: isOperating, start_time: value(form, 'start_time') || null,
      end_time: value(form, 'end_time') || null, exception_reason: value(form, 'exception_reason') || null,
    })
  }

  async function createHoliday(form: HTMLFormElement) {
    await post('/public-holidays', {
      holiday_date: value(form, 'holiday_date'), name: value(form, 'name'),
      brand_id: numberValue(form, 'brand_id'), description: value(form, 'description') || null,
    })
  }

  async function createWeeklyOff(form: HTMLFormElement) {
    await post('/weekly-offs', {
      employee_id: numberValue(form, 'employee_id'), day_of_week: numberValue(form, 'day_of_week'),
      effective_from: value(form, 'effective_from'), effective_until: value(form, 'effective_until') || null,
    })
  }

  async function createAvailability(form: HTMLFormElement) {
    const specificDate = value(form, 'specific_date')
    const day = numberValue(form, 'day_of_week')
    if (!specificDate && day === null) throw new Error('Choose a weekday or a specific date.')
    const availableInput = form.elements.namedItem('is_available') as HTMLInputElement
    await post('/availability', {
      employee_id: numberValue(form, 'employee_id'),
      day_of_week: day, specific_date: specificDate || null,
      start_time: value(form, 'start_time') || null, end_time: value(form, 'end_time') || null,
      is_available: availableInput.checked, reason: value(form, 'reason') || null,
    })
  }

  async function createLeave(form: HTMLFormElement) {
    await post('/leaves', {
      employee_id: numberValue(form, 'employee_id'), start_date: value(form, 'start_date'),
      end_date: value(form, 'end_date'), leave_type: value(form, 'leave_type'), reason: value(form, 'reason') || null,
    })
  }

  async function createAssignment(form: HTMLFormElement) {
    if (!selectedRoster) throw new Error('Select a draft roster first.')
    await post('/roster-assignments', {
      roster_id: selectedRoster, employee_id: numberValue(form, 'employee_id'),
      brand_id: numberValue(form, 'brand_id'), process_id: numberValue(form, 'process_id'),
      assignment_date: value(form, 'assignment_date'), start_time: value(form, 'start_time'),
      end_time: value(form, 'end_time'), status: 'assigned', assignment_source: 'manual',
      notes: value(form, 'notes') || 'Manual roster adjustment',
    })
    await refreshSchedule()
  }

  async function resolveConflict(conflictId: number) {
    const notes = window.prompt('Enter how this conflict was resolved:')
    if (!notes) return
    try {
      await patch(`/rosters/conflicts/${conflictId}/resolve`, { resolution_notes: notes, resolved_by: null })
      await refreshConflicts(); notify('success', 'Conflict marked as resolved. Revalidate the roster before publishing.')
    } catch (error) { notify('error', error instanceof Error ? error.message : 'Unable to resolve conflict.') }
  }

  async function reviewLeave(leaveId: number, status: 'approved' | 'rejected') {
    try {
      await patch(`/leaves/${leaveId}`, { status, reviewed_by: null })
      await refreshCore()
      notify('success', `Leave request ${status}.`)
    } catch (error) { notify('error', error instanceof Error ? error.message : 'Unable to update leave request.') }
  }

  const activeEmployees = employees.filter((e) => e.is_active)
  const activeBrands = brands.filter((b) => b.is_active !== false)
  const activeProcesses = processes.filter((p) => p.is_active !== false)
  const activePods = pods.filter((p) => p.is_active !== false)

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="brand-lockup"><div className="brand-mark">R</div><div><strong>RosterOS</strong><span>OPERATIONS PLATFORM</span></div></div>
        <div className="workspace-label">WORKSPACE</div>
        <nav className="navigation">
          {nav.map((item) => (
            <button key={item.id} className={`nav-item ${tab === item.id ? 'active' : ''}`} onClick={() => setTab(item.id)}>
              <span className="nav-icon">{item.icon}</span>{item.label}
              {item.id === 'conflicts' && summary.selected_roster_open_conflicts > 0 && <span className="nav-count">{summary.selected_roster_open_conflicts}</span>}
            </button>
          ))}
        </nav>
        <div className="sidebar-footer"><div className="avatar">OM</div><div><strong>Operations Manager</strong><span>Roster administrator</span></div><span className="online-dot" /></div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div><div className="eyebrow">SMART ROSTER MANAGEMENT</div><h1>{nav.find((item) => item.id === tab)?.label}</h1></div>
          <div className="topbar-actions"><span className="system-status"><i /> API workspace</span><button className="icon-button" title="Refresh data" onClick={() => { void refreshCore(); void refreshSummary(); }}>↻</button></div>
        </header>

        {notice && <div className={`notice ${notice.type}`}><span>{notice.type === 'success' ? '✓' : '!'}</span>{notice.text}<button onClick={() => setNotice(null)}>×</button></div>}
        {loading && <div className="loading-line">Refreshing workspace data…</div>}

        {tab === 'overview' && (
          <section className="page-stack">
            <div className="welcome-row"><div><div className="eyebrow">CONTROL CENTRE</div><h2>Good planning starts with clear coverage.</h2><p>Monitor team capacity, generate monthly rosters, and resolve scheduling issues before publishing.</p></div><div className="date-chip"><span>LOCAL DATE</span><strong>{new Date().toLocaleDateString('en-IN', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' })}</strong></div></div>
            <div className="metric-grid">
              <Metric label="Active employees" value={summary.active_employees ?? 0} icon="♙" tone="blue" />
              <Metric label="Brands" value={summary.active_brands ?? 0} icon="◇" tone="violet" />
              <Metric label="Operational pods" value={summary.active_pods ?? 0} icon="⌘" tone="teal" />
              <Metric label="Processes" value={summary.active_processes ?? 0} icon="▤" tone="amber" />
            </div>
            <div className="two-column">
              <div className="panel generate-panel">
                <div className="panel-heading"><div><span className="eyebrow">AUTOMATION</span><h3>Generate a monthly roster</h3></div><span className="panel-icon">✦</span></div>
                <p className="muted">The scheduler considers allocations, weekly offs, leave, availability, working rules and staffing minimums.</p>
                <form onSubmit={(e) => submitAction(e, generateRoster)} className="form-grid">
                  <Field label="Roster name" name="name" placeholder="December 2026 Roster" required />
                  <Field label="Roster owner" name="created_by" select options={activeEmployees.map((e) => ({ value: e.id, label: `${e.full_name} · ${e.employee_code}` }))} placeholder="Select an owner (optional)" />
                  <Field label="Start date" name="start_date" type="date" required />
                  <Field label="End date" name="end_date" type="date" required />
                  <Field label="Default shift start" name="default_start_time" type="time" defaultValue="09:00" />
                  <Field label="Default shift end" name="default_end_time" type="time" defaultValue="18:00" />
                  <div className="form-wide"><Field label="Notes" name="notes" placeholder="Monthly roster preparation" /></div>
                  <div className="form-wide form-actions"><button className="primary-button" disabled={working}>{working ? 'Generating…' : '✦ Generate draft roster'}</button><span className="hint">Generated rosters remain drafts until validated and published.</span></div>
                </form>
              </div>
              <div className="panel recent-panel">
                <div className="panel-heading"><div><span className="eyebrow">RECENT ACTIVITY</span><h3>Roster workspace</h3></div><button className="text-button" onClick={() => setTab('rosters')}>View all →</button></div>
                {rosters.length ? <div className="roster-list">{rosters.slice(0, 5).map((roster) => <RosterListItem key={roster.id} roster={roster} onOpen={() => { setSelectedRoster(roster.id); setTab('schedule') }} />)}</div> : <Empty text="No rosters created yet. Generate your first monthly roster." />}
                <div className="workspace-foot"><div><strong>{summary.total_rosters ?? 0}</strong><span>Total rosters</span></div><div><strong>{summary.active_staffing_rules ?? 0}</strong><span>Active staffing rules</span></div></div>
              </div>
            </div>
            <div className="panel guide-panel"><div><span className="eyebrow">RECOMMENDED WORKFLOW</span><h3>Plan → Generate → Validate → Publish</h3><p>Set up allocations and staffing rules first. The scheduler will report coverage gaps instead of silently filling invalid shifts.</p></div><div className="workflow-steps"><Step n="01" label="Configure resources" /><Step n="02" label="Generate monthly plan" /><Step n="03" label="Resolve conflicts" /><Step n="04" label="Publish roster" /></div></div>
          </section>
        )}

        {tab === 'rosters' && (
          <section className="page-stack">
            <SectionIntro title="Roster management" subtitle="Create, inspect, validate and publish monthly staffing plans." />
            <div className="panel table-panel"><div className="panel-heading"><div><h3>All rosters</h3><span className="muted small">Draft rosters can be edited. Published rosters are locked.</span></div><button className="secondary-button" onClick={() => setTab('overview')}>+ Generate roster</button></div>
              {rosters.length ? <div className="table-wrap"><table><thead><tr><th>Roster</th><th>Period</th><th>Status</th><th>Published</th><th>Actions</th></tr></thead><tbody>{rosters.map((r) => <tr key={r.id}><td><strong>{r.name}</strong><span className="cell-sub">Roster #{r.id}</span></td><td>{shortDate(r.start_date)} – {shortDate(r.end_date)}</td><td><Status value={r.status} /></td><td>{r.published_at ? new Date(r.published_at).toLocaleDateString() : '—'}</td><td><div className="row-actions"><button className="small-button" onClick={() => { setSelectedRoster(r.id); setTab('schedule') }}>Open schedule</button><button className="small-button subtle" onClick={() => { setSelectedRoster(r.id); setTab('conflicts') }}>Review</button></div></td></tr>)}</tbody></table></div> : <Empty text="No rosters are available yet." />}
            </div>
          </section>
        )}

        {tab === 'schedule' && (
          <section className="page-stack">
            <SectionIntro title="Schedule explorer" subtitle="Switch between company-wide, pod, brand, process and employee schedules." />
            <div className="panel schedule-panel">
              <div className="schedule-toolbar"><label className="select-label">Selected roster<select value={selectedRoster} onChange={(e) => setSelectedRoster(e.target.value ? Number(e.target.value) : '')}><option value="">Choose roster</option>{rosters.map((r) => <option value={r.id} key={r.id}>{r.name} · {r.status}</option>)}</select></label><div className="toolbar-actions"><button className="secondary-button" onClick={validateSelectedRoster} disabled={!selectedRoster || working}>Validate</button><button className="secondary-button" onClick={() => selectedRoster && window.open(`${API_ROOT}/rosters/${selectedRoster}/export.csv`, '_blank', 'noopener,noreferrer')} disabled={!selectedRoster}>Export CSV</button><button className="primary-button compact" onClick={publishSelectedRoster} disabled={!selectedRoster || working || selectedRosterObject?.status !== 'draft'}>Publish roster</button></div></div>
              {selectedRosterObject && <div className="selected-roster-banner"><div><strong>{selectedRosterObject.name}</strong><span>{shortDate(selectedRosterObject.start_date)} – {shortDate(selectedRosterObject.end_date)}</span></div><Status value={selectedRosterObject.status} /></div>}
              <div className="view-switcher">{(['company', 'pods', 'brands', 'processes', 'employees'] as const).map((mode) => <button key={mode} className={scheduleMode === mode ? 'selected' : ''} onClick={() => setScheduleMode(mode)}>{mode[0].toUpperCase() + mode.slice(1)}</button>)}</div>
              {!selectedRoster ? <Empty text="Select or generate a roster to view its schedule." /> : scheduleMode === 'company' ? <AssignmentTable rows={schedule.assignments ?? []} /> : (schedule.groups ?? []).length ? <div className="group-list">{(schedule.groups ?? []).map((group) => <div className="group-block" key={group.id}><div className="group-heading"><strong>{group.name}</strong><span>{group.assignments.length} assignments</span></div><AssignmentTable rows={group.assignments} /></div>)}</div> : <Empty text={`No ${scheduleMode} schedule groups are available for this roster.`} />}
            </div>
            {selectedRosterObject?.status === 'draft' && <div className="panel manual-panel"><div className="panel-heading"><div><span className="eyebrow">MANUAL ADJUSTMENT</span><h3>Add a shift assignment</h3></div></div><p className="muted">Manual changes go through the same employee, allocation, operating, leave and overlap checks as generated assignments.</p>
              <form onSubmit={(e) => submitAction(e, createAssignment)} className="form-grid">
                <Field label="Employee" name="employee_id" select required options={activeEmployees.map((e) => ({ value: e.id, label: `${e.full_name} · ${e.employee_code}` }))} />
                <Field label="Brand" name="brand_id" select required options={activeBrands.map((b) => ({ value: b.id, label: b.name }))} />
                <Field label="Process" name="process_id" select required options={activeProcesses.map((p) => ({ value: p.id, label: p.name }))} />
                <Field label="Assignment date" name="assignment_date" type="date" required />
                <Field label="Start time" name="start_time" type="time" defaultValue="09:00" required />
                <Field label="End time" name="end_time" type="time" defaultValue="18:00" required />
                <div className="form-wide form-actions"><button className="primary-button" disabled={working}>Add assignment</button></div>
              </form>
            </div>}
          </section>
        )}

        {tab === 'people' && (
          <section className="page-stack">
            <SectionIntro title="People & pods" subtitle="Maintain the employee directory and operational pod structure." />
            <div className="two-column align-start">
              <div className="panel"><div className="panel-heading"><div><h3>Add an employee</h3><span className="muted small">Employee codes and email addresses must be unique.</span></div></div>
                <form onSubmit={(e) => submitAction(e, createEmployee)} className="form-grid one-col">
                  <Field label="Employee code" name="employee_code" placeholder="EMP031" required />
                  <Field label="Full name" name="full_name" placeholder="Employee name" required />
                  <Field label="Email address" name="email" type="email" placeholder="employee@example.com" required />
                  <Field label="Employment start date" name="employment_start_date" type="date" />
                  <Field label="Maximum hours per week" name="max_hours_per_week" type="number" defaultValue="45" />
                  <Field label="Maximum days per week" name="max_days_per_week" type="number" defaultValue="6" />
                  <button className="primary-button" disabled={working}>Save employee</button>
                </form>
              </div>
              <div className="panel"><div className="panel-heading"><div><h3>Create a pod</h3><span className="muted small">Each pod can have a designated lead.</span></div></div>
                <form onSubmit={(e) => submitAction(e, createPod)} className="form-grid one-col">
                  <Field label="Pod name" name="name" placeholder="Customer Experience Pod" required />
                  <Field label="Pod lead" name="lead_employee_id" select options={activeEmployees.map((e) => ({ value: e.id, label: e.full_name }))} placeholder="Choose pod lead" />
                  <Field label="Description" name="description" placeholder="Team responsibility" />
                  <button className="primary-button" disabled={working}>Save pod</button>
                </form>
              </div>
            </div>
            <div className="panel table-panel"><div className="panel-heading"><h3>Employee directory <span className="count-pill">{employees.length}</span></h3></div><div className="table-wrap"><table><thead><tr><th>Employee</th><th>Code</th><th>Email</th><th>Status</th></tr></thead><tbody>{employees.map((e) => <tr key={e.id}><td><strong>{e.full_name}</strong></td><td>{e.employee_code}</td><td>{e.email}</td><td><Status value={e.is_active ? 'active' : 'inactive'} /></td></tr>)}</tbody></table></div></div>
            <div className="panel table-panel"><div className="panel-heading"><h3>Operational pods <span className="count-pill">{pods.length}</span></h3></div><SimpleEntityTable rows={pods} /></div>
          </section>
        )}

        {tab === 'resources' && (
          <section className="page-stack">
            <SectionIntro title="Brands & allocations" subtitle="Define client processes and explicitly allocate people and pods to brand-process work." />
            <div className="two-column align-start">
              <div className="panel"><div className="panel-heading"><h3>Add a brand</h3></div><form onSubmit={(e) => submitAction(e, createBrand)} className="form-grid one-col"><Field label="Brand name" name="name" required placeholder="Brand name" /><Field label="Description" name="description" placeholder="Brand details" /><button className="primary-button" disabled={working}>Save brand</button></form></div>
              <div className="panel"><div className="panel-heading"><h3>Add a process</h3></div><form onSubmit={(e) => submitAction(e, createProcess)} className="form-grid one-col"><Field label="Process name" name="name" required placeholder="Customer Support" /><Field label="Process code" name="code" required placeholder="CS" /><Field label="Description" name="description" placeholder="Process responsibility" /><button className="primary-button" disabled={working}>Save process</button></form></div>
            </div>
            <div className="panel allocation-panel"><div className="panel-heading"><div><span className="eyebrow">RESOURCE MAPPING</span><h3>Allocate an employee to a brand-process</h3></div><span className="panel-icon">↗</span></div><p className="muted">This creates the brand-process link, employee skill, pod membership, pod responsibility and direct employee allocation in one action.</p>
              <form onSubmit={(e) => submitAction(e, createAllocation)} className="form-grid">
                <Field label="Employee" name="employee_id" select required options={activeEmployees.map((e) => ({ value: e.id, label: `${e.full_name} · ${e.employee_code}` }))} />
                <Field label="Brand" name="brand_id" select required options={activeBrands.map((b) => ({ value: b.id, label: b.name }))} />
                <Field label="Process" name="process_id" select required options={activeProcesses.map((p) => ({ value: p.id, label: p.name }))} />
                <Field label="Operational pod" name="pod_id" select required options={activePods.map((p) => ({ value: p.id, label: p.name }))} />
                <div className="form-wide form-actions"><button className="primary-button" disabled={working}>Save complete allocation</button></div>
              </form>
            </div>
            <div className="two-column align-start"><div className="panel table-panel"><div className="panel-heading"><h3>Brands <span className="count-pill">{brands.length}</span></h3></div><SimpleEntityTable rows={brands} /></div><div className="panel table-panel"><div className="panel-heading"><h3>Processes <span className="count-pill">{processes.length}</span></h3></div><SimpleEntityTable rows={processes} /></div></div>
          </section>
        )}

        {tab === 'rules' && (
          <section className="page-stack">
            <SectionIntro title="Rules & holidays" subtitle="Configure process operating days, minimum coverage, employee weekly offs, leave and public holidays." />
            <div className="two-column align-start">
              <div className="panel"><div className="panel-heading"><h3>Staffing rule</h3></div><form onSubmit={(e) => submitAction(e, createStaffingRule)} className="form-grid one-col">
                <Field label="Brand" name="brand_id" select required options={activeBrands.map((b) => ({ value: b.id, label: b.name }))} />
                <Field label="Process" name="process_id" select required options={activeProcesses.map((p) => ({ value: p.id, label: p.name }))} />
                <Field label="Day of week" name="day_of_week" select required options={weekDays.map(([label, val]) => ({ value: val, label }))} />
                <Field label="Minimum employees" name="minimum_employees" type="number" defaultValue="1" required />
                <Field label="Maximum employees (optional)" name="maximum_employees" type="number" placeholder="No maximum" />
                <label className="check-row"><input type="checkbox" name="is_operating" defaultChecked /> Process operates on this weekday</label>
                <label className="check-row"><input type="checkbox" name="works_on_sundays" /> Allow Sunday operations</label>
                <label className="check-row"><input type="checkbox" name="works_on_public_holidays" /> Allow public-holiday operations</label>
                <button className="primary-button" disabled={working}>Save staffing rule</button>
              </form></div>
              <div className="panel"><div className="panel-heading"><h3>Public holiday</h3></div><form onSubmit={(e) => submitAction(e, createHoliday)} className="form-grid one-col">
                <Field label="Holiday date" name="holiday_date" type="date" required />
                <Field label="Holiday name" name="name" placeholder="Public holiday name" required />
                <Field label="Scope" name="brand_id" select options={activeBrands.map((b) => ({ value: b.id, label: b.name }))} placeholder="All brands (global)" />
                <Field label="Description" name="description" placeholder="Optional details" />
                <button className="primary-button" disabled={working}>Add holiday</button>
              </form></div>
              <div className="panel"><div className="panel-heading"><h3>Brand operating-calendar exception</h3></div><form onSubmit={(e) => submitAction(e, createOperatingCalendarEntry)} className="form-grid one-col">
                <Field label="Brand" name="brand_id" select required options={activeBrands.map((b) => ({ value: b.id, label: b.name }))} />
                <Field label="Calendar date" name="calendar_date" type="date" required />
                <label className="check-row"><input type="checkbox" name="is_operating" defaultChecked /> Brand operates on this date</label>
                <Field label="Operating hours start (optional)" name="start_time" type="time" />
                <Field label="Operating hours end (optional)" name="end_time" type="time" />
                <Field label="Exception reason" name="exception_reason" placeholder="Holiday coverage exception / special closure" />
                <button className="primary-button" disabled={working}>Save calendar exception</button>
              </form></div>
            </div>
            <div className="two-column align-start">
              <div className="panel"><div className="panel-heading"><h3>Employee availability</h3></div><form onSubmit={(e) => submitAction(e, createAvailability)} className="form-grid one-col">
                <Field label="Employee" name="employee_id" select required options={activeEmployees.map((e) => ({ value: e.id, label: e.full_name }))} />
                <Field label="Recurring weekday (optional)" name="day_of_week" select options={weekDays.map(([label, val]) => ({ value: val, label }))} placeholder="Use specific date instead" />
                <Field label="Specific date (optional)" name="specific_date" type="date" />
                <Field label="Available from (optional)" name="start_time" type="time" />
                <Field label="Available until (optional)" name="end_time" type="time" />
                <label className="check-row"><input type="checkbox" name="is_available" defaultChecked /> Employee is available in this period</label>
                <Field label="Reason" name="reason" placeholder="Availability note" />
                <button className="primary-button" disabled={working}>Save availability</button>
              </form></div>
              <div className="panel"><div className="panel-heading"><h3>Employee weekly off</h3></div><form onSubmit={(e) => submitAction(e, createWeeklyOff)} className="form-grid one-col">
                <Field label="Employee" name="employee_id" select required options={activeEmployees.map((e) => ({ value: e.id, label: e.full_name }))} />
                <Field label="Weekly off day" name="day_of_week" select required options={weekDays.map(([label, val]) => ({ value: val, label }))} />
                <Field label="Effective from" name="effective_from" type="date" required />
                <Field label="Effective until" name="effective_until" type="date" />
                <button className="primary-button" disabled={working}>Save weekly off</button>
              </form></div>
              <div className="panel"><div className="panel-heading"><h3>Planned leave / comp-off</h3></div><form onSubmit={(e) => submitAction(e, createLeave)} className="form-grid one-col">
                <Field label="Employee" name="employee_id" select required options={activeEmployees.map((e) => ({ value: e.id, label: e.full_name }))} />
                <Field label="Leave type" name="leave_type" select required options={[{ value: 'Casual Leave', label: 'Casual Leave' }, { value: 'Sick Leave', label: 'Sick Leave' }, { value: 'Comp-Off', label: 'Comp-Off' }]} />
                <Field label="Start date" name="start_date" type="date" required />
                <Field label="End date" name="end_date" type="date" required />
                <Field label="Reason" name="reason" placeholder="Optional reason" />
                <button className="primary-button" disabled={working}>Submit leave request</button><span className="hint">Leave requests start as pending. Approve or reject them in the request list below.</span>
              </form></div>
            </div>
            <div className="panel table-panel"><div className="panel-heading"><h3>Staffing rules <span className="count-pill">{staffingRules.length}</span></h3></div><div className="table-wrap"><table><thead><tr><th>Brand ID</th><th>Process ID</th><th>Day</th><th>Minimum</th><th>Maximum</th><th>Sunday</th><th>Holiday</th></tr></thead><tbody>{staffingRules.map((r) => <tr key={r.id}><td>{r.brand_id}</td><td>{r.process_id}</td><td>{weekDays[r.day_of_week]?.[0]}</td><td>{r.minimum_employees}</td><td>{r.maximum_employees ?? '—'}</td><td>{r.works_on_sundays ? 'Yes' : 'No'}</td><td>{r.works_on_public_holidays ? 'Yes' : 'No'}</td></tr>)}</tbody></table></div></div>
            <div className="panel table-panel"><div className="panel-heading"><h3>Public holidays <span className="count-pill">{holidays.length}</span></h3></div><div className="table-wrap"><table><thead><tr><th>Date</th><th>Holiday</th><th>Scope</th><th>Description</th></tr></thead><tbody>{holidays.map((h) => <tr key={h.id}><td>{shortDate(h.holiday_date)}</td><td><strong>{h.name}</strong></td><td>{h.brand_id ? brands.find((b) => b.id === h.brand_id)?.name ?? `Brand ${h.brand_id}` : 'All brands'}</td><td>{h.description || '—'}</td></tr>)}</tbody></table></div></div>
            <div className="panel table-panel"><div className="panel-heading"><h3>Brand operating-calendar exceptions <span className="count-pill">{calendarEntries.length}</span></h3></div><div className="table-wrap"><table><thead><tr><th>Date</th><th>Brand</th><th>Open</th><th>Hours</th><th>Reason</th></tr></thead><tbody>{calendarEntries.map((entry) => <tr key={entry.id}><td>{shortDate(entry.calendar_date)}</td><td>{brands.find((b) => b.id === entry.brand_id)?.name ?? `Brand ${entry.brand_id}`}</td><td>{entry.is_operating ? 'Yes' : 'No'}</td><td>{entry.start_time ? `${timeLabel(entry.start_time)} – ${timeLabel(entry.end_time)}` : '—'}</td><td>{entry.exception_reason || '—'}</td></tr>)}</tbody></table></div></div>
            <div className="panel table-panel"><div className="panel-heading"><h3>Leave & comp-off requests <span className="count-pill">{leaves.length}</span></h3></div><div className="table-wrap"><table><thead><tr><th>Employee</th><th>Type</th><th>Dates</th><th>Status</th><th>Review</th></tr></thead><tbody>{leaves.map((leave) => <tr key={leave.id}><td>{employees.find((e) => e.id === leave.employee_id)?.full_name ?? `Employee ${leave.employee_id}`}</td><td>{leave.leave_type}</td><td>{shortDate(leave.start_date)} – {shortDate(leave.end_date)}</td><td><Status value={leave.status} /></td><td>{leave.status === 'pending' ? <div className="row-actions"><button className="small-button" onClick={() => reviewLeave(leave.id, 'approved')}>Approve</button><button className="small-button subtle" onClick={() => reviewLeave(leave.id, 'rejected')}>Reject</button></div> : '—'}</td></tr>)}</tbody></table></div></div>
            <div className="panel table-panel"><div className="panel-heading"><h3>Availability rules <span className="count-pill">{availability.length}</span></h3></div><div className="table-wrap"><table><thead><tr><th>Employee</th><th>When</th><th>Hours</th><th>Availability</th><th>Reason</th></tr></thead><tbody>{availability.map((a) => <tr key={a.id}><td>{employees.find((e) => e.id === a.employee_id)?.full_name ?? `Employee ${a.employee_id}`}</td><td>{a.specific_date ? shortDate(a.specific_date) : weekDays[a.day_of_week]?.[0] ?? '—'}</td><td>{a.start_time ? `${timeLabel(a.start_time)} – ${timeLabel(a.end_time)}` : 'Full day'}</td><td><Status value={a.is_available ? 'available' : 'unavailable'} /></td><td>{a.reason || '—'}</td></tr>)}</tbody></table></div></div>
          </section>
        )}

        {tab === 'conflicts' && (
          <section className="page-stack">
            <SectionIntro title="Validation & conflicts" subtitle="Coverage gaps and constraint violations must be resolved before a roster can be published." />
            <div className="panel conflict-toolbar"><label className="select-label">Selected roster<select value={selectedRoster} onChange={(e) => setSelectedRoster(e.target.value ? Number(e.target.value) : '')}><option value="">Choose roster</option>{rosters.map((r) => <option value={r.id} key={r.id}>{r.name}</option>)}</select></label><div className="toolbar-actions"><button className="secondary-button" disabled={!selectedRoster || working} onClick={validateSelectedRoster}>↻ Revalidate roster</button><button className="primary-button compact" disabled={!selectedRoster || selectedRosterObject?.status !== 'draft' || working} onClick={publishSelectedRoster}>Publish</button></div></div>
            {selectedRosterObject && <div className="metric-grid compact-grid"><Metric label="Roster assignments" value={summary.selected_roster_assignments ?? 0} icon="▤" tone="blue" /><Metric label="Open conflicts" value={conflicts.filter((c) => c.status === 'open').length} icon="⚑" tone="amber" /><Metric label="Resolved" value={conflicts.filter((c) => c.status === 'resolved').length} icon="✓" tone="teal" /><Metric label="Roster status" value={selectedRosterObject.status.toUpperCase()} icon="◷" tone="violet" /></div>}
            <div className="panel table-panel"><div className="panel-heading"><div><h3>Validation results</h3><span className="muted small">Run revalidation after any schedule, leave or availability change.</span></div></div>
              {conflicts.length ? <div className="conflict-list">{conflicts.map((c) => <div className={`conflict-card ${c.status}`} key={c.id}><div className="conflict-symbol">{c.status === 'resolved' ? '✓' : '!'}</div><div className="conflict-body"><div className="conflict-title"><strong>{String(c.conflict_type ?? c.type ?? 'Conflict').replaceAll('_', ' ')}</strong><Status value={c.status} /></div><p>{c.description}</p>{c.resolution_notes && <span className="resolution-note">Resolution: {c.resolution_notes}</span>}</div><div className="conflict-action">{c.status === 'open' && <button className="small-button" onClick={() => resolveConflict(c.id)}>Mark resolved</button>}</div></div>)}</div> : <Empty text="No conflicts are recorded for this roster. Run validation to check coverage and constraints." />}
            </div>
          </section>
        )}

        <footer className="footer"><span>RosterOS · Smart Roster Management System</span><span>FastAPI + PostgreSQL + React</span></footer>
      </main>
    </div>
  )
}

function Metric({ label, value, icon, tone }: { label: string; value: string | number; icon: string; tone: string }) {
  return <div className="metric-card"><div className={`metric-icon ${tone}`}>{icon}</div><div><span>{label}</span><strong>{value}</strong></div><div className="metric-accent" /></div>
}
function SectionIntro({ title, subtitle }: { title: string; subtitle: string }) {
  return <div className="section-intro"><div><div className="eyebrow">WORKSPACE</div><h2>{title}</h2><p>{subtitle}</p></div></div>
}
function Field({ label, name, type = 'text', placeholder, required, defaultValue, select, options = [] }: {
  label: string; name: string; type?: string; placeholder?: string; required?: boolean;
  defaultValue?: string; select?: boolean; options?: { value: string | number; label: string }[]
}) {
  return <label className="field"><span>{label}{required && <i> *</i>}</span>{select ? <select name={name} defaultValue="" required={required}><option value="">{placeholder || 'Select an option'}</option>{options.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}</select> : <input name={name} type={type} placeholder={placeholder} required={required} defaultValue={defaultValue} />}</label>
}
function Status({ value }: { value: string }) {
  const key = String(value).toLowerCase()
  return <span className={`status-pill ${key}`}>{value}</span>
}
function RosterListItem({ roster, onOpen }: { roster: Roster; onOpen: () => void }) {
  return <button className="roster-list-item" onClick={onOpen}><div className="roster-mini-icon">▤</div><div className="roster-mini-copy"><strong>{roster.name}</strong><span>{shortDate(roster.start_date)} – {shortDate(roster.end_date)}</span></div><Status value={roster.status} /><span className="chevron">›</span></button>
}
function AssignmentTable({ rows }: { rows: Assignment[] }) {
  if (!rows.length) return <Empty text="No assignments in this view." />
  return <div className="table-wrap"><table className="assignment-table"><thead><tr><th>Date</th><th>Employee</th><th>Brand / Process</th><th>Shift</th><th>Pod</th><th>Status</th></tr></thead><tbody>{rows.map((r) => <tr key={r.assignment_id}><td><strong>{shortDate(r.date)}</strong></td><td><strong>{r.employee.name}</strong><span className="cell-sub">{r.employee.code}</span></td><td><strong>{r.brand.name}</strong><span className="cell-sub">{r.process.code} · {r.process.name}</span></td><td>{timeLabel(r.start_time)} – {timeLabel(r.end_time)}</td><td>{r.pods.map((p) => p.name).join(', ') || '—'}</td><td><Status value={r.status} /></td></tr>)}</tbody></table></div>
}
function SimpleEntityTable({ rows }: { rows: Named[] }) {
  if (!rows.length) return <Empty text="No records available." />
  return <div className="entity-list">{rows.slice(0, 12).map((row) => <div key={row.id} className="entity-row"><span className="entity-dot" /><strong>{row.name}</strong><span className="muted">#{row.id}</span><Status value={row.is_active === false ? 'inactive' : 'active'} /></div>)}</div>
}
function Empty({ text }: { text: string }) { return <div className="empty-state"><div className="empty-icon">◇</div><p>{text}</p></div> }
function Step({ n, label }: { n: string; label: string }) { return <div className="step"><span>{n}</span><strong>{label}</strong></div> }
