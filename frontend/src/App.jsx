import React, { useEffect, useMemo, useState } from 'react'
import {
  Activity, AlertTriangle, ArrowDownRight, ArrowUpRight, Boxes, Building2,
  CalendarClock, CheckCircle2, ChevronDown, CircleHelp, ClipboardList,
  Database, Download, Gauge, LayoutDashboard, Menu, Package, RefreshCw,
  Search, ShieldAlert, ShieldCheck, Truck, X
} from 'lucide-react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis
} from 'recharts'

const API = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const nav = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'suppliers', label: 'Suppliers', icon: Building2 },
  { id: 'inventory', label: 'Inventory', icon: Boxes },
  { id: 'orders', label: 'Purchase orders', icon: ClipboardList },
  { id: 'risks', label: 'Risk register', icon: ShieldAlert },
  { id: 'quality', label: 'Data quality', icon: ShieldCheck },
  { id: 'model', label: 'ML prototype', icon: Activity },
]
const money = n => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(n || 0))
const number = n => new Intl.NumberFormat('en-IN').format(Number(n || 0))
const pct = n => `${Number(n || 0).toFixed(1)}%`
const date = value => value ? new Date(value).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : '—'

async function request(path) {
  const response = await fetch(`${API}${path}`)
  const body = await response.json().catch(() => ({}))
  if (!response.ok) throw new Error(body.detail || `Request failed (${response.status})`)
  return body
}

function Badge({ children, tone = 'neutral' }) { return <span className={`badge ${tone}`}>{children}</span> }
function Panel({ title, subtitle, action, children, className = '' }) {
  return <section className={`panel ${className}`}><div className="panel-head"><div><h3>{title}</h3>{subtitle && <p>{subtitle}</p>}</div>{action}</div>{children}</section>
}
function Empty({ text = 'No records found.' }) { return <div className="empty">{text}</div> }
function Loading() { return <div className="loading"><span className="spinner" /> Loading live database data…</div> }
function ErrorState({ message, retry }) { return <div className="error-state"><AlertTriangle size={20}/><div><strong>Unable to load live data</strong><p>{message}</p><button className="btn secondary" onClick={retry}><RefreshCw size={14}/> Retry</button></div></div> }

function Table({ columns, rows, empty = 'No matching records.' }) {
  if (!rows?.length) return <Empty text={empty} />
  return <div className="table-wrap"><table><thead><tr>{columns.map(c => <th key={c.key}>{c.label}</th>)}</tr></thead><tbody>{rows.map((row, i) => <tr key={row.order_id || row.product_id || row.supplier_id || row.entity_id || i}>{columns.map(c => <td key={c.key}>{c.render ? c.render(row[c.key], row) : (row[c.key] ?? '—')}</td>)}</tr>)}</tbody></table></div>
}
function Metric({ label, value, detail, icon: Icon, tone = 'blue', trend }) {
  return <div className="metric"><div className="metric-top"><span>{label}</span><span className={`metric-icon ${tone}`}><Icon size={18}/></span></div><div className="metric-value">{value}</div><div className="metric-foot">{trend && <span className={trend > 0 ? 'up' : 'down'}>{trend > 0 ? <ArrowUpRight size={13}/> : <ArrowDownRight size={13}/>}</span>}{detail}</div></div>
}
function ChartTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return <div className="chart-tooltip"><strong>{label}</strong>{payload.map(p => <div key={p.dataKey}><span style={{ background: p.color }} />{p.name}: {p.value}</div>)}</div>
}

export default function App() {
  const [page, setPage] = useState('overview')
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [health, setHealth] = useState({ loading: true, data: null, error: '' })
  const [overview, setOverview] = useState(null)
  const [payload, setPayload] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('ALL')
  const [lastUpdated, setLastUpdated] = useState(null)

  const refreshHealth = async () => {
    setHealth({ loading: true, data: null, error: '' })
    try { const data = await request('/api/health'); setHealth({ loading: false, data, error: '' }) }
    catch (e) { setHealth({ loading: false, data: null, error: e.message }) }
  }
  const loadPage = async (target = page) => {
    setLoading(true); setError('')
    try {
      let data
      if (target === 'overview') { data = await request('/api/overview'); setOverview(data); setPayload(data) }
      else if (target === 'suppliers') { data = await request(`/api/suppliers${search ? `?search=${encodeURIComponent(search)}` : ''}`); setPayload(data.items) }
      else if (target === 'inventory') { const q = new URLSearchParams(); if (search) q.set('search', search); if (filter !== 'ALL') q.set('status', filter); data = await request(`/api/inventory?${q}`); setPayload(data.items) }
      else if (target === 'orders') { const q = new URLSearchParams(); if (search) q.set('search', search); if (filter !== 'ALL') q.set('performance', filter); data = await request(`/api/orders?${q}`); setPayload(data.items) }
      else if (target === 'risks') { data = await request(`/api/risks${filter !== 'ALL' ? `?priority=${encodeURIComponent(filter)}` : ''}`); setPayload(data.items) }
      else if (target === 'quality') { data = await request('/api/quality'); setPayload(data) }
      else if (target === 'model') { data = await request('/api/model'); setPayload(data) }
      setLastUpdated(new Date())
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }
  useEffect(() => { refreshHealth() }, [])
  useEffect(() => { loadPage(page) }, [page])
  useEffect(() => { if (page !== 'overview') { const timer = setTimeout(() => loadPage(page), 250); return () => clearTimeout(timer) } }, [search, filter])

  const go = id => { setPage(id); setSearch(''); setFilter('ALL'); setSidebarOpen(false) }
  const title = nav.find(n => n.id === page)?.label || 'Overview'
  const supplierChart = overview?.supplier_performance?.map(s => ({ name: s.supplier_name, onTime: Number(s.completed_orders ? s.on_time_orders / s.completed_orders * 100 : 0), late: Number(s.late_orders || 0) })) || []
  const inventoryChart = overview?.inventory_status?.map(i => ({ name: i.product_name, stock: Number(i.stock_on_hand), reorder: Number(i.reorder_point) })) || []
  const riskCounts = useMemo(() => {
    const rows = overview?.risk_register || []
    const map = {}
    rows.forEach(r => map[r.priority] = (map[r.priority] || 0) + 1)
    return Object.entries(map).map(([name, value]) => ({ name, value }))
  }, [overview])
  const exportRows = (rows, filename) => {
    if (!rows?.length) return
    const keys = Object.keys(rows[0])
    const csv = [keys.join(','), ...rows.map(r => keys.map(k => `"${String(r[k] ?? '').replaceAll('"','""')}"`).join(','))].join('\n')
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const a = document.createElement('a'); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url)
  }

  return <div className="app-shell">
    <aside className={`sidebar ${sidebarOpen ? 'open' : ''}`}>
      <div className="brand"><div className="brand-mark"><ShieldCheck size={22}/></div><div><strong>SUPPLY<span>SHIELD</span></strong><small>INTELLIGENCE PLATFORM</small></div><button className="mobile-close" onClick={() => setSidebarOpen(false)}><X size={18}/></button></div>
      <div className="workspace"><span className="workspace-dot"/><div><strong>Operations workspace</strong><small>Supply chain control tower</small></div><ChevronDown size={15}/></div>
      <div className="nav-label">WORKSPACE</div>
      <nav>{nav.map(item => <button key={item.id} className={`nav-item ${page === item.id ? 'active' : ''}`} onClick={() => go(item.id)}><item.icon size={18}/><span>{item.label}</span>{item.id === 'risks' && <i className="nav-pulse"/>}</button>)}</nav>
      <div className="sidebar-bottom"><div className="side-status"><span className={`status-dot ${health.data ? 'online' : 'offline'}`}/><div><strong>{health.data ? 'Database connected' : 'Database unavailable'}</strong><small>{health.data ? `MySQL ${health.data.version || ''}` : 'Check local API and MySQL'}</small></div></div><div className="sidebar-foot">SUPPLYSHIELD • LOCAL INSTANCE</div></div>
    </aside>
    {sidebarOpen && <div className="scrim" onClick={() => setSidebarOpen(false)}/>}
    <main className="main">
      <header className="topbar"><div className="top-left"><button className="menu-btn" onClick={() => setSidebarOpen(true)}><Menu size={20}/></button><div className="crumb">Workspace <span>/</span> <strong>{title}</strong></div></div><div className="top-actions"><div className={`connection-pill ${health.data ? 'connected' : 'disconnected'}`}><span className="status-dot"/>{health.data ? 'MySQL Connected' : 'API Disconnected'}</div><button className="icon-btn" title="Refresh" onClick={() => { refreshHealth(); loadPage() }}><RefreshCw size={17}/></button><div className="avatar">SS</div></div></header>
      <div className="content">
        <div className="page-heading"><div><div className="eyebrow">SUPPLY CHAIN INTELLIGENCE</div><h1>{page === 'overview' ? 'Good operations, better decisions.' : title}</h1><p>{page === 'overview' ? 'A live view of supplier performance, inventory health and delivery risk.' : `Explore ${title.toLowerCase()} using your connected SupplyShield MySQL data.`}</p></div><div className="heading-actions"><span className="updated">{lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString()}` : 'Live database view'}</span><button className="btn primary" onClick={() => { refreshHealth(); loadPage() }}><RefreshCw size={15}/> Refresh data</button></div></div>
        {health.error && <div className="notice warning"><AlertTriangle size={17}/><div><strong>Backend connection required</strong><p>{health.error}. Start the FastAPI server and ensure your project .env points to your local MySQL database.</p></div></div>}
        {error && <ErrorState message={error} retry={() => loadPage()}/>}
        {loading && !error && <Loading/>}
        {!loading && !error && page === 'overview' && overview && <Overview data={overview} supplierChart={supplierChart} inventoryChart={inventoryChart} riskCounts={riskCounts} go={go}/>}
        {!loading && !error && page === 'suppliers' && <Suppliers rows={payload} search={search} setSearch={setSearch} exportRows={exportRows}/>}
        {!loading && !error && page === 'inventory' && <Inventory rows={payload} search={search} setSearch={setSearch} filter={filter} setFilter={setFilter} exportRows={exportRows}/>}
        {!loading && !error && page === 'orders' && <Orders rows={payload} search={search} setSearch={setSearch} filter={filter} setFilter={setFilter} exportRows={exportRows}/>}
        {!loading && !error && page === 'risks' && <Risks rows={payload} filter={filter} setFilter={setFilter} exportRows={exportRows}/>}
        {!loading && !error && page === 'quality' && <Quality data={payload}/>}
        {!loading && !error && page === 'model' && <Model data={payload}/>}
        <footer className="footer"><span>© {new Date().getFullYear()} SupplyShield Intelligence</span><span><span className="status-dot online"/> Read-only analytics • MySQL source</span></footer>
      </div>
    </main>
  </div>
}

function Overview({ data, supplierChart, inventoryChart, riskCounts, go }) {
  const k = data.kpis
  const pieColors = ['#f16a58','#f4b45f','#50b89a','#8d9aac']
  return <>
    <div className="metrics-grid">
      <Metric label="Active suppliers" value={number(k.suppliers)} detail="Registered suppliers" icon={Building2} tone="blue"/>
      <Metric label="Purchase orders" value={number(k.purchase_orders)} detail={`${number(k.completed_orders)} completed deliveries`} icon={ClipboardList} tone="violet"/>
      <Metric label="On-time delivery" value={pct(k.on_time_pct)} detail={`${number(k.late_orders)} late orders`} icon={Truck} tone="teal"/>
      <Metric label="Critical inventory" value={number(k.critical_inventory)} detail={`${number(k.products)} products monitored`} icon={AlertTriangle} tone="orange"/>
      <Metric label="Inventory value" value={money(k.inventory_value)} detail="Based on current stock × unit cost" icon={Package} tone="green"/>
    </div>
    <div className="chart-grid">
      <Panel title="Supplier delivery performance" subtitle="On-time delivery rate by supplier" action={<button className="text-btn" onClick={() => go('suppliers')}>View suppliers →</button>}>
        {supplierChart.length ? <div className="chart-box"><ResponsiveContainer width="100%" height="100%"><BarChart data={supplierChart} layout="vertical" margin={{ left: 18, right: 18 }}><CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#263449"/><XAxis type="number" domain={[0,100]} tick={{ fill:'#8d9aab', fontSize:11 }} axisLine={false} tickLine={false}/><YAxis type="category" dataKey="name" width={125} tick={{ fill:'#b7c2d0', fontSize:11 }} axisLine={false} tickLine={false}/><Tooltip content={<ChartTooltip/>}/><Bar dataKey="onTime" name="On-time %" fill="#45b89b" radius={[0,5,5,0]} barSize={17}/></BarChart></ResponsiveContainer></div> : <Empty/>}
      </Panel>
      <Panel title="Inventory position" subtitle="Available stock compared with reorder points" action={<button className="text-btn" onClick={() => go('inventory')}>View inventory →</button>}>
        {inventoryChart.length ? <div className="chart-box"><ResponsiveContainer width="100%" height="100%"><BarChart data={inventoryChart} margin={{ left: 0, right: 12 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#263449"/><XAxis dataKey="name" tick={{ fill:'#8d9aab', fontSize:10 }} axisLine={false} tickLine={false}/><YAxis tick={{ fill:'#8d9aab', fontSize:11 }} axisLine={false} tickLine={false}/><Tooltip content={<ChartTooltip/>}/><Bar dataKey="stock" name="Stock on hand" fill="#5c8de8" radius={[5,5,0,0]}/><Bar dataKey="reorder" name="Reorder point" fill="#e8ad59" radius={[5,5,0,0]}/></BarChart></ResponsiveContainer></div> : <Empty/>}
      </Panel>
      <Panel title="Risk distribution" subtitle="Priorities in the current risk register">
        <div className="donut-layout">{riskCounts.length ? <><div className="donut"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={riskCounts} dataKey="value" nameKey="name" innerRadius={54} outerRadius={78} paddingAngle={3}><Cell fill="#ef705e"/><Cell fill="#e9b15e"/><Cell fill="#5d91e8"/><Cell fill="#49b99b"/></Pie><Tooltip/></PieChart></ResponsiveContainer></div><div className="legend">{riskCounts.map((r,i)=><div key={r.name}><span style={{background:pieColors[i%pieColors.length]}}/>{r.name}<strong>{r.value}</strong></div>)}</div></> : <Empty/>}</div>
      </Panel>
      <Panel title="Recent purchase orders" subtitle="Latest orders from the operational database" action={<button className="text-btn" onClick={() => go('orders')}>All orders →</button>}>
        <div className="mini-list">{data.recent_orders.map(o=><div className="mini-row" key={o.order_id}><div className="mini-icon"><Package size={16}/></div><div className="mini-main"><strong>{o.order_id}</strong><small>{o.supplier_name} · {o.product_name}</small></div><Badge tone={o.delivery_performance === 'LATE' ? 'red' : o.delivery_performance === 'ON TIME' ? 'green' : 'amber'}>{o.delivery_performance}</Badge></div>)}</div>
      </Panel>
    </div>
    <Panel title="Priority risk register" subtitle="Items requiring attention, based on current database records" action={<button className="text-btn" onClick={() => go('risks')}>Open risk register →</button>}>
      <Table rows={data.risk_register} columns={[
        {key:'entity_name',label:'Entity'},{key:'risk_type',label:'Type'},
        {key:'priority',label:'Priority',render:v=><Badge tone={v==='CRITICAL'||v==='HIGH RISK'?'red':v==='HIGH'||v==='MEDIUM RISK'?'amber':'blue'}>{v}</Badge>},
        {key:'key_indicator',label:'Evidence'},{key:'recommended_action',label:'Recommended action'}
      ]}/>
    </Panel>
  </>
}
function Toolbar({ search, setSearch, children, onExport }) {
  return <div className="toolbar"><div className="searchbox"><Search size={16}/><input value={search ?? ''} onChange={e=>setSearch?.(e.target.value)} placeholder="Search records…"/></div><div className="toolbar-right">{children}{onExport && <button className="btn secondary" onClick={onExport}><Download size={15}/> Export CSV</button>}</div></div>
}
function Suppliers({ rows, search, setSearch, exportRows }) {
  return <Panel title="Supplier performance" subtitle="Delivery reliability and late-order history"><Toolbar search={search} setSearch={setSearch} onExport={()=>exportRows(rows,'supplyshield-suppliers.csv')}/><Table rows={rows} columns={[
    {key:'supplier_name',label:'Supplier'},{key:'total_orders',label:'Total orders'},
    {key:'completed_orders',label:'Completed'},{key:'late_orders',label:'Late orders'},
    {key:'on_time_delivery_pct',label:'On-time rate',render:v=><strong className={Number(v)>=80?'good':Number(v)>=50?'warn':'bad'}>{v==null?'—':pct(v)}</strong>},
    {key:'average_late_days',label:'Avg. delay (days)',render:v=>v??'—'}
  ]}/></Panel>
}
function Inventory({ rows, search, setSearch, filter, setFilter, exportRows }) {
  return <Panel title="Inventory health" subtitle="Stock cover, reorder gaps and inventory valuation"><Toolbar search={search} setSearch={setSearch} onExport={()=>exportRows(rows,'supplyshield-inventory.csv')}><select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All statuses</option><option>CRITICAL</option><option>REORDER</option><option>LOW COVER</option><option>HEALTHY</option><option>CHECK DEMAND</option></select></Toolbar><Table rows={rows} columns={[
    {key:'product_name',label:'Product'},{key:'category',label:'Category'},{key:'stock_on_hand',label:'Stock'},
    {key:'reorder_point',label:'Reorder point'},{key:'stock_cover_days',label:'Cover days',render:v=>v==null?'—':`${v} days`},
    {key:'units_to_reorder',label:'Units to reorder'},{key:'inventory_value',label:'Inventory value',render:v=>money(v)},
    {key:'inventory_status',label:'Status',render:v=><Badge tone={v==='CRITICAL'?'red':v==='LOW COVER'||v==='REORDER'?'amber':'green'}>{v}</Badge>}
  ]}/></Panel>
}
function Orders({ rows, search, setSearch, filter, setFilter, exportRows }) {
  return <Panel title="Purchase orders" subtitle="Order-level delivery performance and variance"><Toolbar search={search} setSearch={setSearch} onExport={()=>exportRows(rows,'supplyshield-orders.csv')}><select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All delivery outcomes</option><option>ON TIME</option><option>LATE</option><option>NOT DELIVERED</option></select></Toolbar><Table rows={rows} columns={[
    {key:'order_id',label:'Order ID'},{key:'supplier_name',label:'Supplier'},{key:'product_name',label:'Product'},
    {key:'quantity',label:'Quantity'},{key:'order_date',label:'Order date',render:date},
    {key:'expected_delivery_date',label:'Expected',render:date},{key:'actual_delivery_date',label:'Actual',render:date},
    {key:'delivery_variance_days',label:'Variance (days)',render:v=>v==null?'—':v},
    {key:'delivery_performance',label:'Performance',render:v=><Badge tone={v==='LATE'?'red':v==='ON TIME'?'green':'amber'}>{v}</Badge>}
  ]}/></Panel>
}
function Risks({ rows, filter, setFilter, exportRows }) {
  return <Panel title="Unified risk register" subtitle="Rule-based supplier and inventory prioritisation"><Toolbar search="" setSearch={()=>{}} onExport={()=>exportRows(rows,'supplyshield-risk-register.csv')}><select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All priorities</option>{['CRITICAL','HIGH RISK','HIGH','MEDIUM RISK','REORDER','CHECK DEMAND','LIMITED DATA','LOW RISK','NORMAL'].map(x=><option key={x}>{x}</option>)}</select></Toolbar><Table rows={rows} columns={[
    {key:'risk_type',label:'Risk type'},{key:'entity_name',label:'Entity'},
    {key:'risk_score',label:'Risk score'},{key:'priority',label:'Priority',render:v=><Badge tone={v==='CRITICAL'||v==='HIGH RISK'?'red':v==='HIGH'||v==='MEDIUM RISK'?'amber':'blue'}>{v}</Badge>},
    {key:'key_indicator',label:'Evidence'},{key:'recommended_action',label:'Recommended action'}
  ]}/></Panel>
}
function Quality({ data }) {
  if (!data?.checks) return <Empty text="Data quality report unavailable."/>
  return <><div className="metrics-grid three"><Metric label="Checks passed" value={`${data.passed}/${data.checks.length}`} detail="Automated validation checks" icon={CheckCircle2} tone="green"/><Metric label="Checks to review" value={data.review} detail="Checks with findings" icon={AlertTriangle} tone="orange"/><Metric label="Total issue rows" value={data.total_issues} detail="Across all validation checks" icon={Database} tone="blue"/></div><Panel title="Data quality checks" subtitle="Read-only validation against the connected MySQL database"><Table rows={data.checks} columns={[{key:'check',label:'Validation check'},{key:'issues',label:'Issue rows'},{key:'status',label:'Result',render:v=><Badge tone={v==='PASS'?'green':'amber'}>{v}</Badge>}]}/></Panel></>
}
function Model({ data }) {
  if (!data?.metadata) return <Empty text="Model metadata unavailable."/>
  const m=data.metadata
  return <div className="model-grid"><Panel title="Delivery-delay model" subtitle="Current machine-learning prototype"><div className="model-status"><div className="model-symbol"><Activity size={24}/></div><div><Badge tone="amber">{m.status || 'Prototype'}</Badge><h2>{m.model_type || 'Model status unavailable'}</h2><p>{data.message}</p></div></div><div className="model-facts"><div><small>Training rows</small><strong>{m.training_rows ?? '—'}</strong></div><div><small>Test rows</small><strong>{m.test_rows ?? '—'}</strong></div><div><small>Data source</small><strong>{m.data_source || '—'}</strong></div><div><small>Target</small><strong>{m.target || '—'}</strong></div></div><div className="notice warning"><CircleHelp size={18}/><div><strong>Prototype limitation</strong><p>{m.limitation || data.message}</p><p>Do not use the current model for real procurement decisions until it is retrained and validated on representative historical outcomes.</p></div></div></Panel><Panel title="Model input features" subtitle="Features expected by the saved prototype">{m.features?.map(f=><div className="feature" key={f}><span>{f.replaceAll('_',' ')}</span><Badge>Input</Badge></div>)}</Panel></div>
}
