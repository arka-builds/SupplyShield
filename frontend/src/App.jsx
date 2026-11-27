import React, { useEffect, useRef, useState } from 'react'
import {
  Activity, AlertTriangle, ArrowDownRight, ArrowUpRight, Boxes, Building2,
  CalendarClock, CheckCircle2, ChevronDown, CircleHelp, ClipboardList,
  Database, Download, Gauge, LayoutDashboard, Menu, Package, RefreshCw,
  Search, ShieldAlert, ShieldCheck, Tags, Truck, X
} from 'lucide-react'
import {
  AddButton, ApiKeyModal, ConfirmDelete, InventoryForm, OrderForm, ProductForm,
  RowActions, SupplierForm, Toasts
} from './crud.jsx'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis
} from 'recharts'

const API = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const nav = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'suppliers', label: 'Suppliers', icon: Building2 },
  { id: 'products', label: 'Products', icon: Tags },
  { id: 'inventory', label: 'Inventory', icon: Boxes },
  { id: 'orders', label: 'Purchase orders', icon: ClipboardList },
  { id: 'risks', label: 'Risk register', icon: ShieldAlert },
  { id: 'quality', label: 'Data quality', icon: ShieldCheck },
  { id: 'model', label: 'ML prototype', icon: Activity },
]
const money = n => new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(Number(n || 0))
const number = n => new Intl.NumberFormat('en-IN').format(Number(n || 0))
const pct = n => `${Number(n || 0).toFixed(1)}%`
const date = value => {
  if (!value) return '—'
  const [y, m, d] = String(value).slice(0, 10).split('-').map(Number)
  return new Date(y, m - 1, d).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' })
}

class AuthError extends Error {}
const keyStore = {
  get: () => { try { return sessionStorage.getItem('ss_api_key') || '' } catch { return '' } },
  set: v => { try { v ? sessionStorage.setItem('ss_api_key', v) : sessionStorage.removeItem('ss_api_key') } catch { /* storage unavailable */ } },
}
const formatDetail = detail => {
  if (Array.isArray(detail)) return detail.map(d => `${(d.loc || []).slice(1).join(' ')}: ${String(d.msg).replace(/^Value error, /, '')}`.replace(/^: /, '')).join('; ')
  return typeof detail === 'string' ? detail : ''
}

async function request(path, { method = 'GET', body } = {}) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const key = keyStore.get()
  if (key && method !== 'GET') headers['X-API-Key'] = key
  let response
  try { response = await fetch(`${API}${path}`, { method, headers, body: body !== undefined ? JSON.stringify(body) : undefined }) }
  catch { throw new Error('Cannot reach the API. Make sure the backend is running.') }
  const data = await response.json().catch(() => ({}))
  if (response.status === 401) { keyStore.set(''); throw new AuthError(formatDetail(data.detail) || 'A valid API key is required for changes.') }
  if (!response.ok) throw new Error(formatDetail(data.detail) || `Request failed (${response.status})`)
  return data
}

const ENTITIES = {
  supplier: { path: '/api/suppliers', id: 'supplier_id', noun: 'supplier', name: r => r.supplier_name },
  product: { path: '/api/products', id: 'product_id', noun: 'product', name: r => r.product_name },
  inventory: { path: '/api/inventory', id: 'product_id', noun: 'inventory record', name: r => r.product_name },
  order: { path: '/api/orders', id: 'order_id', noun: 'purchase order', name: r => r.order_id },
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
  return <div className="table-wrap"><table><thead><tr>{columns.map(c => <th key={c.key}>{c.label}</th>)}</tr></thead><tbody>{rows.map((row, i) => <tr key={`${row.risk_type || ''}${row.order_id || row.product_id || row.supplier_id || row.entity_id || i}`}>{columns.map(c => <td key={c.key}>{c.render ? c.render(row[c.key], row) : (row[c.key] ?? '—')}</td>)}</tr>)}</tbody></table></div>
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
  const [lookups, setLookups] = useState(null)
  const [modal, setModal] = useState(null)
  const [toasts, setToasts] = useState([])
  const [keyPrompt, setKeyPrompt] = useState(null)
  const reqId = useRef(0)

  const toast = (text, tone = 'success') => {
    const id = Date.now() + Math.random()
    setToasts(t => [...t, { id, text, tone }])
    setTimeout(() => setToasts(t => t.filter(x => x.id !== id)), 4500)
  }
  const refreshHealth = async () => {
    setHealth(h => ({ ...h, loading: true }))
    try { const data = await request('/api/health'); setHealth({ loading: false, data, error: '' }) }
    catch (e) { setHealth({ loading: false, data: null, error: e.message }) }
  }
  const loadLookups = async () => { try { setLookups(await request('/api/lookups')) } catch { /* forms retry on open */ } }
  const loadPage = async (target = page) => {
    const id = ++reqId.current
    setLoading(true); setError('')
    const qs = obj => { const q = new URLSearchParams(); Object.entries(obj).forEach(([k, v]) => v && q.set(k, v)); const t = q.toString(); return t ? `?${t}` : '' }
    try {
      let data, next
      if (target === 'overview') { data = await request('/api/overview'); next = data }
      else if (target === 'suppliers') { data = await request(`/api/suppliers${qs({ search })}`); next = data.items }
      else if (target === 'products') { data = await request(`/api/products${qs({ search })}`); next = data.items }
      else if (target === 'inventory') { data = await request(`/api/inventory${qs({ search, status: filter !== 'ALL' && filter })}`); next = data.items }
      else if (target === 'orders') { data = await request(`/api/orders${qs({ search, performance: filter !== 'ALL' && filter })}`); next = data.items }
      else if (target === 'risks') { data = await request(`/api/risks${qs({ priority: filter !== 'ALL' && filter })}`); next = data.items }
      else if (target === 'quality') { data = await request('/api/quality'); next = data }
      else if (target === 'model') { data = await request('/api/model'); next = data }
      if (id !== reqId.current) return // a newer request superseded this one
      if (target === 'overview') setOverview(data)
      setPayload(next)
      setLastUpdated(new Date())
      setLoading(false)
    } catch (e) { if (id === reqId.current) { setError(e.message); setLoading(false) } }
  }
  // Runs a create/update/delete; resolves on success, rejects with a message the form displays.
  const write = async (method, path, body) => {
    const attempt = async () => {
      const result = await request(path, { method, body })
      toast(result.message || 'Saved.')
      setModal(null)
      loadLookups(); refreshHealth()
      await loadPage()
    }
    try { await attempt() }
    catch (e) {
      if (!(e instanceof AuthError)) throw e
      await new Promise((resolve, reject) => setKeyPrompt({
        retry: () => attempt().then(resolve, reject),
        cancel: () => reject(new Error('An API key is required to save changes.')),
      }))
    }
  }
  useEffect(() => { refreshHealth(); loadLookups() }, [])
  const serverSearch = ['suppliers', 'products', 'inventory', 'orders'].includes(page) ? search : ''
  useEffect(() => {
    const timer = setTimeout(() => loadPage(page), serverSearch ? 250 : 0)
    return () => clearTimeout(timer)
  }, [page, serverSearch, filter])

  const open = (type, record = null) => { loadLookups(); setModal({ type, record }) }
  const submitFor = (entity, record) => body => record
    ? write('PUT', `${ENTITIES[entity].path}/${record[ENTITIES[entity].id]}`, body)
    : write('POST', ENTITIES[entity].path, body)
  const actions = entity => ({ onEdit: r => open(entity, r), onDelete: r => setModal({ type: 'delete', entity, record: r }) })
  const addLabel = { suppliers: ['Add supplier', 'supplier'], products: ['Add product', 'product'], inventory: ['Add stock record', 'inventory'], orders: ['New order', 'order'] }[page]

  const go = id => { setPayload(null); setLoading(true); setPage(id); setSearch(''); setFilter('ALL'); setSidebarOpen(false) }
  const title = nav.find(n => n.id === page)?.label || 'Overview'
  const supplierChart = overview?.supplier_performance?.map(s => ({ name: s.supplier_name, onTime: Number(s.completed_orders ? s.on_time_orders / s.completed_orders * 100 : 0), late: Number(s.late_orders || 0) })) || []
  const inventoryChart = overview?.inventory_status?.map(i => ({ name: i.product_name, stock: Number(i.stock_on_hand), reorder: Number(i.reorder_point) })) || []
  const riskCounts = overview?.risk_counts || []
  const exportRows = (rows, filename) => {
    if (!rows?.length) return
    const keys = Object.keys(rows[0])
    const cell = v => { let t = String(v ?? ''); if (/^[=+\-@\t\r]/.test(t) && Number.isNaN(Number(t))) t = `'${t}`; return `"${t.replaceAll('"', '""')}"` }
    const csv = [keys.join(','), ...rows.map(r => keys.map(k => cell(r[k])).join(','))].join('\r\n')
    const url = URL.createObjectURL(new Blob(['\ufeff', csv], { type: 'text/csv;charset=utf-8' }))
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
        <div className="page-heading"><div><div className="eyebrow">SUPPLY CHAIN INTELLIGENCE</div><h1>{page === 'overview' ? 'Good operations, better decisions.' : title}</h1><p>{page === 'overview' ? 'A live view of supplier performance, inventory health and delivery risk.' : `Explore ${title.toLowerCase()} using your connected SupplyShield MySQL data.`}</p></div><div className="heading-actions"><span className="updated">{lastUpdated ? `Updated ${lastUpdated.toLocaleTimeString()}` : 'Live database view'}</span><button className="btn secondary" onClick={() => { refreshHealth(); loadPage() }}><RefreshCw size={15}/> Refresh</button>{addLabel && <AddButton label={addLabel[0]} onClick={() => open(addLabel[1])}/>}</div></div>
        {health.error && <div className="notice warning"><AlertTriangle size={17}/><div><strong>Backend connection required</strong><p>{health.error}. Start the FastAPI server and ensure your project .env points to your local MySQL database.</p></div></div>}
        {error && <ErrorState message={error} retry={() => loadPage()}/>}
        {loading && !error && <Loading/>}
        {!loading && !error && page === 'overview' && overview && <Overview data={overview} supplierChart={supplierChart} inventoryChart={inventoryChart} riskCounts={riskCounts} go={go}/>}
        {!loading && !error && page === 'suppliers' && <Suppliers rows={payload} search={search} setSearch={setSearch} exportRows={exportRows} {...actions('supplier')}/>}
        {!loading && !error && page === 'products' && <Products rows={payload} search={search} setSearch={setSearch} exportRows={exportRows} {...actions('product')}/>}
        {!loading && !error && page === 'inventory' && <Inventory rows={payload} search={search} setSearch={setSearch} filter={filter} setFilter={setFilter} exportRows={exportRows} {...actions('inventory')}/>}
        {!loading && !error && page === 'orders' && <Orders rows={payload} search={search} setSearch={setSearch} filter={filter} setFilter={setFilter} exportRows={exportRows} {...actions('order')}/>}
        {!loading && !error && page === 'risks' && <Risks rows={payload} search={search} setSearch={setSearch} filter={filter} setFilter={setFilter} exportRows={exportRows}/>}
        {!loading && !error && page === 'quality' && <Quality data={payload}/>}
        {!loading && !error && page === 'model' && <Model data={payload}/>}
        <footer className="footer"><span>© {new Date().getFullYear()} SupplyShield Intelligence</span><span><span className="status-dot online"/> Live analytics • MySQL source</span></footer>
      </div>
    </main>
    {modal?.type === 'supplier' && <SupplierForm record={modal.record} onClose={() => setModal(null)} onSubmit={submitFor('supplier', modal.record)}/>}
    {modal?.type === 'product' && <ProductForm record={modal.record} onClose={() => setModal(null)} onSubmit={submitFor('product', modal.record)}/>}
    {modal?.type === 'inventory' && <InventoryForm record={modal.record} lookups={lookups} onClose={() => setModal(null)} onSubmit={submitFor('inventory', modal.record)}/>}
    {modal?.type === 'order' && <OrderForm record={modal.record} lookups={lookups} onClose={() => setModal(null)} onSubmit={submitFor('order', modal.record)}/>}
    {modal?.type === 'delete' && <ConfirmDelete title={`Delete ${ENTITIES[modal.entity].noun}?`} onClose={() => setModal(null)}
      message={`"${ENTITIES[modal.entity].name(modal.record)}" will be permanently removed. This cannot be undone.`}
      onConfirm={() => write('DELETE', `${ENTITIES[modal.entity].path}/${modal.record[ENTITIES[modal.entity].id]}`)}/>}
    {keyPrompt && <ApiKeyModal onClose={() => { keyPrompt.cancel(); setKeyPrompt(null) }} onSave={k => { keyStore.set(k); const { retry } = keyPrompt; setKeyPrompt(null); retry() }}/>}
    <Toasts toasts={toasts} dismiss={id => setToasts(t => t.filter(x => x.id !== id))}/>
  </div>
}

const riskColor = name => ({ CRITICAL: '#ef705e', 'HIGH RISK': '#ef705e', HIGH: '#e9b15e', 'MEDIUM RISK': '#e9b15e', REORDER: '#5d91e8', 'CHECK DEMAND': '#8d9aac', 'LIMITED DATA': '#8d9aac', 'LOW RISK': '#49b99b', NORMAL: '#49b99b' }[name] || '#8d9aac')

function Overview({ data, supplierChart, inventoryChart, riskCounts, go }) {
  const k = data.kpis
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
      <Panel title="Risk distribution" subtitle="All items in the current risk register">
        <div className="donut-layout">{riskCounts.length ? <><div className="donut"><ResponsiveContainer width="100%" height="100%"><PieChart><Pie data={riskCounts} dataKey="value" nameKey="name" innerRadius={54} outerRadius={78} paddingAngle={3}>{riskCounts.map(r => <Cell key={r.name} fill={riskColor(r.name)}/>)}</Pie><Tooltip/></PieChart></ResponsiveContainer></div><div className="legend">{riskCounts.map(r=><div key={r.name}><span style={{background:riskColor(r.name)}}/>{r.name}<strong>{r.value}</strong></div>)}</div></> : <Empty/>}</div>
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
const actionCol = ({ onEdit, onDelete }) => ({ key: '_actions', label: '', render: (_, row) => <RowActions onEdit={() => onEdit(row)} onDelete={() => onDelete(row)}/> })
function Suppliers({ rows, search, setSearch, exportRows, onEdit, onDelete }) {
  return <Panel title="Supplier performance" subtitle="Manage suppliers and review delivery reliability"><Toolbar search={search} setSearch={setSearch} onExport={()=>exportRows(rows,'supplyshield-suppliers.csv')}/><Table rows={rows} columns={[
    {key:'supplier_id',label:'ID'},{key:'supplier_name',label:'Supplier'},{key:'supplier_region',label:'Region'},{key:'supplier_category',label:'Category'},
    {key:'total_orders',label:'Orders'},{key:'completed_orders',label:'Completed'},{key:'late_orders',label:'Late'},
    {key:'on_time_delivery_pct',label:'On-time rate',render:v=>v==null?'—':<strong className={Number(v)>=80?'good':Number(v)>=50?'warn':'bad'}>{pct(v)}</strong>},
    {key:'average_late_days',label:'Avg. delay (days)',render:v=>v??'—'},
    actionCol({ onEdit, onDelete })
  ]}/></Panel>
}
function Products({ rows, search, setSearch, exportRows, onEdit, onDelete }) {
  return <Panel title="Product catalogue" subtitle="Products that can be ordered and stocked"><Toolbar search={search} setSearch={setSearch} onExport={()=>exportRows(rows,'supplyshield-products.csv')}/><Table rows={rows} columns={[
    {key:'product_id',label:'ID'},{key:'product_name',label:'Product'},{key:'category',label:'Category'},
    {key:'unit_cost',label:'Unit cost',render:v=>money(v)},
    actionCol({ onEdit, onDelete })
  ]}/></Panel>
}
function Inventory({ rows, search, setSearch, filter, setFilter, exportRows, onEdit, onDelete }) {
  return <Panel title="Inventory health" subtitle="Stock cover, reorder gaps and inventory valuation"><Toolbar search={search} setSearch={setSearch} onExport={()=>exportRows(rows,'supplyshield-inventory.csv')}><select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All statuses</option><option>CRITICAL</option><option>REORDER</option><option>LOW COVER</option><option>HEALTHY</option><option>CHECK DEMAND</option></select></Toolbar><Table rows={rows} columns={[
    {key:'product_name',label:'Product'},{key:'category',label:'Category'},{key:'stock_on_hand',label:'Stock'},
    {key:'reorder_point',label:'Reorder point'},{key:'average_daily_demand',label:'Daily demand'},{key:'stock_cover_days',label:'Cover days',render:v=>v==null?'—':`${v} days`},
    {key:'units_to_reorder',label:'To reorder'},{key:'inventory_value',label:'Inventory value',render:v=>money(v)},
    {key:'inventory_status',label:'Status',render:v=><Badge tone={v==='CRITICAL'?'red':v==='LOW COVER'||v==='REORDER'?'amber':'green'}>{v}</Badge>},
    actionCol({ onEdit, onDelete })
  ]}/></Panel>
}
function Orders({ rows, search, setSearch, filter, setFilter, exportRows, onEdit, onDelete }) {
  return <Panel title="Purchase orders" subtitle="Create, edit and track orders and their delivery variance"><Toolbar search={search} setSearch={setSearch} onExport={()=>exportRows(rows,'supplyshield-orders.csv')}><select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All delivery outcomes</option><option>ON TIME</option><option>LATE</option><option>NOT DELIVERED</option></select></Toolbar><Table rows={rows} columns={[
    {key:'order_id',label:'Order ID'},{key:'supplier_name',label:'Supplier'},{key:'product_name',label:'Product'},
    {key:'quantity',label:'Qty'},{key:'order_status',label:'Status'},{key:'order_date',label:'Ordered',render:date},
    {key:'expected_delivery_date',label:'Expected',render:date},{key:'actual_delivery_date',label:'Actual',render:date},
    {key:'delivery_variance_days',label:'Variance (days)',render:v=>v==null?'—':v},
    {key:'delivery_performance',label:'Performance',render:v=><Badge tone={v==='LATE'?'red':v==='ON TIME'?'green':'amber'}>{v}</Badge>},
    actionCol({ onEdit, onDelete })
  ]}/></Panel>
}
function Risks({ rows, search, setSearch, filter, setFilter, exportRows }) {
  const q = (search || '').toLowerCase()
  const shown = q ? (rows || []).filter(r => [r.entity_name, r.risk_type, r.key_indicator, r.recommended_action].some(v => String(v ?? '').toLowerCase().includes(q))) : rows
  return <Panel title="Unified risk register" subtitle="Rule-based supplier and inventory prioritisation"><Toolbar search={search} setSearch={setSearch} onExport={()=>exportRows(shown,'supplyshield-risk-register.csv')}><select value={filter} onChange={e=>setFilter(e.target.value)}><option value="ALL">All priorities</option>{['CRITICAL','HIGH RISK','HIGH','MEDIUM RISK','REORDER','CHECK DEMAND','LIMITED DATA','LOW RISK','NORMAL'].map(x=><option key={x}>{x}</option>)}</select></Toolbar><Table rows={shown} columns={[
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
  const v=m.validation
  return <div className="model-grid"><Panel title="Delivery-delay model" subtitle="Current machine-learning prototype"><div className="model-status"><div className="model-symbol"><Activity size={24}/></div><div><Badge tone="amber">{m.status || 'Prototype'}</Badge><h2>{m.model_type || 'Model status unavailable'}</h2><p>{data.message}</p></div></div><div className="model-facts"><div><small>Training rows</small><strong>{m.training_rows ?? '—'}</strong></div><div><small>Test rows</small><strong>{m.test_rows ?? '—'}</strong></div><div><small>Data source</small><strong>{m.data_source || '—'}</strong></div><div><small>Target</small><strong>{m.target || '—'}</strong></div></div><div className="notice warning"><CircleHelp size={18}/><div><strong>Prototype limitation</strong><p>{m.limitation || data.message}</p><p>Do not use the current model for real procurement decisions until it is retrained and validated on representative historical outcomes.</p></div></div></Panel><Panel title="Model input features" subtitle="Features expected by the saved prototype">{m.features?.map(f=><div className="feature" key={f}><span>{f.replaceAll('_',' ')}</span><Badge>Input</Badge></div>)}</Panel>{v && <Panel className="wide-panel" title="Validation report" subtitle="Time-aware validation, baselines and leakage review (run validate_delivery_model.py)"><div className="model-status"><div><Badge tone={v.status==='CANDIDATE'?'green':'amber'}>{v.status}</Badge></div></div><div className="model-facts"><div><small>Hold-out ROC-AUC (newest 20%)</small><strong>{v.time_holdout_roc_auc ?? '—'}</strong></div><div><small>Supplier-average baseline AUC</small><strong>{v.supplier_baseline_roc_auc ?? '—'}</strong></div><div><small>Expanding-window CV AUC</small><strong>{v.cv_roc_auc_mean ?? '—'}</strong></div><div><small>Train/test accuracy gap</small><strong>{v.train_test_gap ?? '—'}</strong></div><div><small>Leakage checks</small><strong>{v.leakage_checks_passed ? 'Passed' : 'Review'}</strong></div><div><small>Top features</small><strong>{(v.top_features||[]).join(', ').replaceAll('_',' ') || '—'}</strong></div></div>{v.notes?.length ? <ul className="validation-notes">{v.notes.map(n=><li key={n}>{n}</li>)}</ul> : null}</Panel>}</div>
}
