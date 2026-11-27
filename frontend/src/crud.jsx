import React, { useEffect, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, Pencil, Plus, Trash2, X } from 'lucide-react'

/* ---------- small shared UI ---------- */
export function Modal({ title, subtitle, onClose, children, width = 520 }) {
  useEffect(() => {
    const onKey = e => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])
  return <div className="modal-scrim" onMouseDown={e => e.target === e.currentTarget && onClose()}>
    <div className="modal" style={{ maxWidth: width }} role="dialog" aria-modal="true" aria-label={title}>
      <div className="modal-head"><div><h3>{title}</h3>{subtitle && <p>{subtitle}</p>}</div><button className="icon-btn" onClick={onClose} aria-label="Close"><X size={16} /></button></div>
      {children}
    </div>
  </div>
}

export function Toasts({ toasts, dismiss }) {
  return <div className="toasts" aria-live="polite">{toasts.map(t =>
    <div key={t.id} className={`toast ${t.tone}`}>{t.tone === 'error' ? <AlertTriangle size={16} /> : <CheckCircle2 size={16} />}<span>{t.text}</span><button onClick={() => dismiss(t.id)} aria-label="Dismiss"><X size={14} /></button></div>)}</div>
}

export function AddButton({ label, onClick }) {
  return <button className="btn primary" onClick={onClick}><Plus size={15} /> {label}</button>
}

export function RowActions({ onEdit, onDelete }) {
  return <div className="row-actions">
    <button className="icon-btn sm" title="Edit" aria-label="Edit" onClick={onEdit}><Pencil size={14} /></button>
    <button className="icon-btn sm danger" title="Delete" aria-label="Delete" onClick={onDelete}><Trash2 size={14} /></button>
  </div>
}

export function ConfirmDelete({ title, message, onConfirm, onClose }) {
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async () => {
    setBusy(true); setError('')
    try { await onConfirm() } catch (e) { setError(e.message); setBusy(false) }
  }
  return <Modal title={title} onClose={onClose} width={440}>
    <p className="modal-text">{message}</p>
    {error && <div className="form-error"><AlertTriangle size={15} /> {error}</div>}
    <div className="modal-actions"><button className="btn secondary" onClick={onClose} disabled={busy}>Cancel</button><button className="btn danger" onClick={run} disabled={busy}>{busy ? 'Deleting…' : 'Delete'}</button></div>
  </Modal>
}

export function ApiKeyModal({ onSave, onClose }) {
  const [value, setValue] = useState('')
  return <Modal title="Editing is protected" subtitle="This server requires an API key for changes." onClose={onClose} width={420}>
    <form onSubmit={e => { e.preventDefault(); onSave(value.trim()) }}>
      <label className="field"><span>API key</span><input type="password" autoFocus value={value} onChange={e => setValue(e.target.value)} placeholder="SUPPLYSHIELD_API_KEY value" /></label>
      <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose}>Cancel</button><button className="btn primary" disabled={!value.trim()}>Save &amp; retry</button></div>
    </form>
  </Modal>
}

/* ---------- generic form ---------- */
function FormModal({ title, subtitle, fields, initial, onSubmit, onClose, submitLabel, validate, onChange, width }) {
  const [values, setValues] = useState(initial)
  const [errors, setErrors] = useState({})
  const [serverError, setServerError] = useState('')
  const [busy, setBusy] = useState(false)
  const first = useRef(null)
  useEffect(() => { first.current?.focus() }, [])

  const set = (name, value) => {
    setErrors(prev => (prev[name] ? { ...prev, [name]: undefined } : prev))
    setValues(prev => {
    const next = { ...prev, [name]: value }
      return onChange ? onChange(next, name, prev) : next
    })
  }

  const submit = async e => {
    e.preventDefault()
    const found = validate ? validate(values) : {}
    setErrors(found)
    if (Object.keys(found).length) return
    setBusy(true); setServerError('')
    try { await onSubmit(values) } catch (err) { setServerError(err.message); setBusy(false) }
  }

  return <Modal title={title} subtitle={subtitle} onClose={onClose} width={width}>
    <form onSubmit={submit} noValidate>
      <div className="form-grid">
        {fields.filter(f => !f.hidden?.(values)).map((f, i) => <label key={f.name} className={`field ${f.wide ? 'wide' : ''} ${errors[f.name] ? 'invalid' : ''}`}>
          <span>{f.label}{f.required && <b> *</b>}</span>
          {f.type === 'select'
            ? <select ref={i === 0 ? first : null} value={values[f.name] ?? ''} disabled={f.readOnly} onChange={e => set(f.name, e.target.value)}><option value="">{f.placeholder || 'Select…'}</option>{f.options.map(o => <option key={o.value} value={o.value}>{o.label}</option>)}</select>
            : <input ref={i === 0 ? first : null} type={f.type || 'text'} step={f.step} min={f.min} value={values[f.name] ?? ''} readOnly={f.readOnly} placeholder={f.placeholder} onChange={e => set(f.name, e.target.value)} />}
          {errors[f.name] ? <em>{errors[f.name]}</em> : f.help && <small>{f.help}</small>}
        </label>)}
      </div>
      {serverError && <div className="form-error"><AlertTriangle size={15} /> {serverError}</div>}
      <div className="modal-actions"><button type="button" className="btn secondary" onClick={onClose} disabled={busy}>Cancel</button><button className="btn primary" disabled={busy}>{busy ? 'Saving…' : submitLabel}</button></div>
    </form>
  </Modal>
}

const req = (v, label) => (String(v ?? '').trim() ? null : `${label} is required.`)
const num = (v, label, { min = 0, integer = false, gt = false } = {}) => {
  if (v === '' || v == null) return `${label} is required.`
  const n = Number(v)
  if (!Number.isFinite(n)) return `${label} must be a number.`
  if (integer && !Number.isInteger(n)) return `${label} must be a whole number.`
  if (gt ? n <= min : n < min) return gt ? `${label} must be greater than ${min}.` : `${label} cannot be below ${min}.`
  return null
}
const compact = errs => Object.fromEntries(Object.entries(errs).filter(([, v]) => v))

/* ---------- entity forms ---------- */
export function SupplierForm({ record, onSubmit, onClose }) {
  const edit = !!record
  return <FormModal title={edit ? 'Edit supplier' : 'Add supplier'} subtitle={edit ? record.supplier_id : 'An ID (S001, S002…) is generated if left blank.'}
    submitLabel={edit ? 'Save changes' : 'Create supplier'} onClose={onClose}
    initial={{ supplier_id: record?.supplier_id ?? '', supplier_name: record?.supplier_name ?? '', supplier_region: record?.supplier_region ?? '', supplier_category: record?.supplier_category ?? '' }}
    fields={[
      ...(edit ? [] : [{ name: 'supplier_id', label: 'Supplier ID', placeholder: 'Auto-generated', help: 'Optional. Letters, numbers, - or _ (max 10).' }]),
      { name: 'supplier_name', label: 'Supplier name', required: true, wide: true },
      { name: 'supplier_region', label: 'Region', required: true, placeholder: 'e.g. East' },
      { name: 'supplier_category', label: 'Category', required: true, placeholder: 'e.g. Electronics' },
    ]}
    validate={v => compact({ supplier_name: req(v.supplier_name, 'Supplier name'), supplier_region: req(v.supplier_region, 'Region'), supplier_category: req(v.supplier_category, 'Category') })}
    onSubmit={v => onSubmit({ supplier_id: v.supplier_id || null, supplier_name: v.supplier_name, supplier_region: v.supplier_region, supplier_category: v.supplier_category })} />
}

export function ProductForm({ record, onSubmit, onClose }) {
  const edit = !!record
  return <FormModal title={edit ? 'Edit product' : 'Add product'} subtitle={edit ? record.product_id : 'An ID (P001, P002…) is generated if left blank.'}
    submitLabel={edit ? 'Save changes' : 'Create product'} onClose={onClose}
    initial={{ product_id: record?.product_id ?? '', product_name: record?.product_name ?? '', category: record?.category ?? '', unit_cost: record?.unit_cost ?? '' }}
    fields={[
      ...(edit ? [] : [{ name: 'product_id', label: 'Product ID', placeholder: 'Auto-generated', help: 'Optional. Letters, numbers, - or _ (max 10).' }]),
      { name: 'product_name', label: 'Product name', required: true, wide: true },
      { name: 'category', label: 'Category', required: true },
      { name: 'unit_cost', label: 'Unit cost (₹)', type: 'number', step: '0.01', min: 0, required: true },
    ]}
    validate={v => compact({ product_name: req(v.product_name, 'Product name'), category: req(v.category, 'Category'), unit_cost: num(v.unit_cost, 'Unit cost') })}
    onSubmit={v => onSubmit({ product_id: v.product_id || null, product_name: v.product_name, category: v.category, unit_cost: Number(v.unit_cost) })} />
}

export function InventoryForm({ record, lookups, onSubmit, onClose }) {
  const edit = !!record
  const stocked = new Set(lookups?.stocked_product_ids || [])
  const options = (lookups?.products || []).filter(p => edit || !stocked.has(p.product_id)).map(p => ({ value: p.product_id, label: `${p.product_name} (${p.product_id})` }))
  return <FormModal title={edit ? 'Update stock' : 'Add inventory record'} subtitle={edit ? `${record.product_name} · ${record.product_id}` : 'Only products without an inventory record are listed.'}
    submitLabel={edit ? 'Save changes' : 'Create record'} onClose={onClose}
    initial={{ product_id: record?.product_id ?? '', stock_on_hand: record?.stock_on_hand ?? '', average_daily_demand: record?.average_daily_demand ?? '', reorder_point: record?.reorder_point ?? '' }}
    fields={[
      ...(edit ? [] : [{ name: 'product_id', label: 'Product', type: 'select', options, required: true, wide: true, placeholder: options.length ? 'Select a product…' : 'All products already stocked' }]),
      { name: 'stock_on_hand', label: 'Stock on hand', type: 'number', min: 0, step: '1', required: true },
      { name: 'reorder_point', label: 'Reorder point', type: 'number', min: 0, step: '1', required: true },
      { name: 'average_daily_demand', label: 'Average daily demand', type: 'number', min: 0, step: '0.01', required: true, wide: true, help: 'Units consumed per day; used for stock-cover days.' },
    ]}
    validate={v => compact({ product_id: edit ? null : req(v.product_id, 'Product'), stock_on_hand: num(v.stock_on_hand, 'Stock', { integer: true }), reorder_point: num(v.reorder_point, 'Reorder point', { integer: true }), average_daily_demand: num(v.average_daily_demand, 'Daily demand') })}
    onSubmit={v => onSubmit({ product_id: edit ? null : v.product_id, stock_on_hand: Number(v.stock_on_hand), average_daily_demand: Number(v.average_daily_demand), reorder_point: Number(v.reorder_point) })} />
}

export function OrderForm({ record, lookups, onSubmit, onClose }) {
  const edit = !!record
  const d = s => (s ? String(s).slice(0, 10) : '')
  const today = new Date().toISOString().slice(0, 10)
  return <FormModal title={edit ? 'Edit purchase order' : 'New purchase order'} subtitle={edit ? record.order_id : 'An ID (PO1011…) is generated if left blank.'}
    submitLabel={edit ? 'Save changes' : 'Create order'} onClose={onClose} width={640}
    initial={{
      order_id: record?.order_id ?? '', supplier_id: record?.supplier_id ?? '', product_id: record?.product_id ?? '',
      order_date: d(record?.order_date) || today, expected_delivery_date: d(record?.expected_delivery_date), actual_delivery_date: d(record?.actual_delivery_date),
      quantity: record?.quantity ?? '', unit_cost: record?.unit_cost ?? '', order_status: record?.order_status ?? 'Pending',
    }}
    onChange={(next, name, prev) => {
      // Pre-fill unit cost from the product catalogue when the product changes.
      if (name === 'product_id') {
        const p = lookups?.products?.find(x => x.product_id === next.product_id)
        if (p && (prev.unit_cost === '' || prev.unit_cost === (lookups.products.find(x => x.product_id === prev.product_id)?.unit_cost))) next = { ...next, unit_cost: p.unit_cost }
      }
      if (name === 'order_status' && next.order_status !== 'Delivered') next = { ...next, actual_delivery_date: '' }
      return next
    }}
    fields={[
      ...(edit ? [] : [{ name: 'order_id', label: 'Order ID', placeholder: 'Auto-generated', wide: true }]),
      { name: 'supplier_id', label: 'Supplier', type: 'select', required: true, options: (lookups?.suppliers || []).map(s => ({ value: s.supplier_id, label: `${s.supplier_name} (${s.supplier_id})` })) },
      { name: 'product_id', label: 'Product', type: 'select', required: true, options: (lookups?.products || []).map(p => ({ value: p.product_id, label: `${p.product_name} (${p.product_id})` })) },
      { name: 'order_date', label: 'Order date', type: 'date', required: true },
      { name: 'expected_delivery_date', label: 'Expected delivery', type: 'date', required: true },
      { name: 'quantity', label: 'Quantity', type: 'number', min: 1, step: '1', required: true },
      { name: 'unit_cost', label: 'Unit cost (₹)', type: 'number', min: 0, step: '0.01', required: true },
      { name: 'order_status', label: 'Status', type: 'select', required: true, options: (lookups?.order_statuses || ['Pending', 'In Transit', 'Delivered', 'Cancelled']).map(s => ({ value: s, label: s })) },
      { name: 'actual_delivery_date', label: 'Actual delivery', type: 'date', required: true, hidden: v => v.order_status !== 'Delivered' },
    ]}
    validate={v => compact({
      supplier_id: req(v.supplier_id, 'Supplier'), product_id: req(v.product_id, 'Product'),
      order_date: req(v.order_date, 'Order date'), expected_delivery_date: req(v.expected_delivery_date, 'Expected delivery') || (v.order_date && v.expected_delivery_date < v.order_date ? 'Cannot be before the order date.' : null),
      quantity: num(v.quantity, 'Quantity', { integer: true, min: 0, gt: true }), unit_cost: num(v.unit_cost, 'Unit cost'),
      order_status: req(v.order_status, 'Status'),
      actual_delivery_date: v.order_status === 'Delivered' ? (req(v.actual_delivery_date, 'Actual delivery') || (v.actual_delivery_date < v.order_date ? 'Cannot be before the order date.' : null)) : null,
    })}
    onSubmit={v => onSubmit({
      order_id: v.order_id || null, supplier_id: v.supplier_id, product_id: v.product_id, order_date: v.order_date,
      expected_delivery_date: v.expected_delivery_date, actual_delivery_date: v.order_status === 'Delivered' ? v.actual_delivery_date : null,
      quantity: Number(v.quantity), unit_cost: Number(v.unit_cost), order_status: v.order_status,
    })} />
}
