import { useEffect, useState } from 'react'
import { api, getToken, setToken } from './api.js'

const PAGE = 20
const STATUS = { done: 'Tamamlandı', too_large: 'Çok büyük, atlandı', llm_error: 'Model cevap vermedi', error: 'Hata' }
const SEVERITY = { high: 'Yüksek', medium: 'Orta', low: 'Düşük' }
const CATEGORY = { bug_risk: 'Hata riski', security: 'Güvenlik', performance: 'Performans', readability: 'Okunabilirlik' }

const day = (s) => new Date(s).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' })
const time = (s) => new Date(s).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })
const seconds = (n) => `${n.toLocaleString('tr-TR')} sn`
const lower = (s) => s.toLocaleLowerCase('tr')

// Adres: #/ (liste) veya #/inceleme/12
function useRoute() {
  const read = () => window.location.hash.match(/^#\/inceleme\/(\d+)$/)?.[1] ?? null
  const [id, setId] = useState(read)
  useEffect(() => {
    const change = () => setId(read())
    window.addEventListener('hashchange', change)
    return () => window.removeEventListener('hashchange', change)
  }, [])
  return id
}

function useApi(path, onUnauthorized) {
  const [state, setState] = useState({ path: null, data: null, error: null })
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    const ctrl = new AbortController()
    api(path, { signal: ctrl.signal })
      .then((data) => setState({ path, data, error: null }))
      .catch((e) => {
        if (e.name === 'AbortError') return
        if (e.status === 401) onUnauthorized()
        else setState({ path, data: null, error: e.message })
      })
    return () => ctrl.abort()
  }, [path, attempt])
  const loading = state.path !== path
  return { data: loading ? null : state.data, error: loading ? null : state.error, loading, reload: () => setAttempt((n) => n + 1) }
}

function Problem({ text, retry }) {
  return (
    <div className="problem" role="alert">
      <p>{text}</p>
      <button onClick={retry}>Yeniden dene</button>
    </div>
  )
}

function Login({ rejected, onLogin }) {
  const [value, setValue] = useState('')
  const submit = (e) => {
    e.preventDefault()
    if (value.trim()) onLogin(value.trim())
  }
  return (
    <form className="login" onSubmit={submit}>
      <h1 className="serif">PR İnceleme Paneli</h1>
      <label htmlFor="token">Panel anahtarı</label>
      <input id="token" type="password" autoComplete="off" autoFocus value={value} onChange={(e) => setValue(e.target.value)} />
      {rejected && <p className="bad" role="alert">Anahtar kabul edilmedi.</p>}
      <button type="submit" className="primary">Giriş yap</button>
    </form>
  )
}

const TABS = { all: 'Tümü', high: 'Yüksek önemli', clean: 'Sorunsuz', failed: 'Tamamlanmayan' }
const ORDER = { high: 0, medium: 1, low: 2 }

// Liste tarihi: bugün, dün ya da tarih
function when(s) {
  const startOf = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate())
  const days = Math.round((startOf(new Date()) - startOf(new Date(s))) / 86400000)
  return days === 0 ? 'Bugün' : days === 1 ? 'Dün' : day(s)
}

// İncelemenin sonucu: tamamlandıysa önem derecesine göre sayılar, değilse durum
function Outcome({ r }) {
  if (r.status !== 'done') return <span className={`pill ${r.status === 'too_large' ? 'pill-skip' : 'pill-fail'}`}>{STATUS[r.status] ?? r.status}</span>
  const shown = Object.keys(SEVERITY).filter((s) => r.severity_counts[s])
  if (!shown.length) return <span className="pill pill-ok">Bulgu yok</span>
  return shown.map((s) => <span key={s} className={`pill pill-${s}`}>{r.severity_counts[s]} {lower(SEVERITY[s])}</span>)
}

// Satırdaki nokta: en yüksek önem derecesi; bulgu yoksa yeşil, inceleme tamamlanmadıysa gri
function dot(r) {
  if (r.status !== 'done') return 'none'
  return Object.keys(SEVERITY).find((s) => r.severity_counts[s]) ?? 'ok'
}

function ReviewList({ onUnauthorized }) {
  const [repo, setRepo] = useState('')
  const [view, setView] = useState('all')
  const [offset, setOffset] = useState(0)
  const { data, error, loading, reload } = useApi(
    `/reviews?limit=${PAGE}&offset=${offset}&view=${view}&repo=${encodeURIComponent(repo)}`, onUnauthorized)
  const [repos, setRepos] = useState([])
  const [counts, setCounts] = useState(null)
  useEffect(() => { if (data) { setRepos(data.repos); setCounts(data.counts) } }, [data])
  const choose = (next) => { setView(next); setOffset(0) }

  return (
    <>
      <div className="head">
        <div>
          <h1 className="serif">İnceleme geçmişi</h1>
          <p>Botun açılan pull request'lere yaptığı incelemeler</p>
        </div>
        <div className="controls">
          <select aria-label="Depo" value={repo} onChange={(e) => { setRepo(e.target.value); setOffset(0) }}>
            <option value="">Bütün depolar</option>
            {repos.map((r) => <option key={r}>{r}</option>)}
          </select>
          <button onClick={reload}>Yenile</button>
        </div>
      </div>
      <div className="tabs" role="tablist" aria-label="İncelemeleri süz">
        {Object.entries(TABS).map(([key, label]) => (
          <button key={key} role="tab" aria-selected={view === key} onClick={() => choose(key)}>
            {label}{counts && <span className="count">{counts[key]}</span>}
          </button>
        ))}
      </div>
      {error && <Problem text={error} retry={reload} />}
      {loading && <p className="muted">Yükleniyor…</p>}
      {data && data.total === 0 && (
        <div className="empty"><p>{view === 'all'
          ? 'Henüz inceleme yok. Botun kurulu olduğu bir depoda pull request açılınca burada görünür.'
          : `"${TABS[view]}" sekmesinde inceleme yok.`}</p></div>
      )}
      {data && data.items.length > 0 && (
        <>
          <ul className="stream">
            {data.items.map((r) => (
              <li key={r.id}>
                <a href={`#/inceleme/${r.id}`} className="stream-row">
                  <span className={`dot dot-${dot(r)}`} aria-hidden="true" />
                  <span className="row-main">
                    <span className="row-title">{r.title}</span>
                    <span className="row-sub">
                      <code>{r.repo} #{r.pr_number}</code>
                      <span>{r.model || 'model yok'}</span>
                      <span>{r.rag_parts === null ? 'RAG yok' : `RAG ${r.rag_parts} parça`}</span>
                    </span>
                  </span>
                  <span className="pills"><Outcome r={r} /></span>
                  <time className="row-when" dateTime={r.created_at}>{when(r.created_at)} <br />{time(r.created_at)}</time>
                </a>
              </li>
            ))}
          </ul>
          <div className="pager">
            <span className="muted">{offset + 1}–{offset + data.items.length} / {data.total}</span>
            <button disabled={offset === 0} onClick={() => setOffset(offset - PAGE)}>Daha yeni</button>
            <button disabled={offset + PAGE >= data.total} onClick={() => setOffset(offset + PAGE)}>Daha eski</button>
          </div>
        </>
      )}
    </>
  )
}

const sevOf = (f) => (SEVERITY[f.severity] ? f.severity : 'other')
const catOf = (f) => (CATEGORY[f.category] ? f.category : 'other')

// Tek satırlık bulgu; tıklayınca açıklama ve öneri altında açılır
function FindingRow({ f, review, open, onToggle }) {
  const href = `https://github.com/${review.repo}/blob/${review.head_sha}/${f.file.split('/').map(encodeURIComponent).join('/')}#L${f.line}`
  const panel = `bulgu-${f.index}`
  return (
    <li className={open ? 'frow open' : 'frow'}>
      <button className="frow-head" aria-expanded={open} aria-controls={panel} onClick={onToggle}>
        <span className={`dot dot-${sevOf(f)}`} aria-hidden="true" />
        <span className="row-main">
          <span className="row-title">{f.title}</span>
          <span className="row-sub">
            <code>{f.file}:{f.line}</code>
            <span className={`kind kind-${catOf(f)}`}>{CATEGORY[f.category] ?? f.category}</span>
          </span>
        </span>
        <span className={`pill pill-${sevOf(f)}`}>{SEVERITY[f.severity] ? lower(SEVERITY[f.severity]) : f.severity}</span>
      </button>
      {open && (
        <div className="frow-body" id={panel}>
          <p>{f.explanation}</p>
          <div className="advice"><strong>Öneri</strong><p>{f.suggestion}</p></div>
          <a href={href} target="_blank" rel="noreferrer">Satırı GitHub'da aç</a>
        </div>
      )}
    </li>
  )
}

// Süzgeç düğmeleri: önem derecesi ve tür; yalnızca bulguda geçenler gösterilir
function chips(findings) {
  const list = [['all', 'Tümü', findings.length, '']]
  for (const [key, label] of Object.entries(SEVERITY)) {
    const n = findings.filter((f) => f.severity === key).length
    if (n) list.push([`sev:${key}`, label, n, `pill-${key}`])
  }
  for (const [key, label] of Object.entries(CATEGORY)) {
    const n = findings.filter((f) => f.category === key).length
    if (n) list.push([`cat:${key}`, label, n, `kind-${key}`])
  }
  return list
}

function ReviewDetail({ id, onUnauthorized }) {
  const { data: r, error, loading, reload } = useApi(`/reviews/${id}`, onUnauthorized)
  const [filter, setFilter] = useState('all')
  const [opened, setOpened] = useState(() => new Set())
  const toggle = (i) => setOpened((prev) => { const next = new Set(prev); next.has(i) ? next.delete(i) : next.add(i); return next })

  const sorted = r ? [...r.findings].sort((a, b) => (ORDER[a.severity] ?? 3) - (ORDER[b.severity] ?? 3)
    || String(a.file).localeCompare(String(b.file)) || a.line - b.line) : []
  const [kind, value] = filter.split(':')
  const shown = sorted.filter((f) => filter === 'all' || (kind === 'sev' ? f.severity : f.category) === value)
  const allOpen = shown.length > 0 && shown.every((f) => opened.has(f.index))
  const setAll = () => setOpened(allOpen ? new Set() : new Set(shown.map((f) => f.index)))

  return (
    <>
      <a href="#/" className="back">İnceleme geçmişine dön</a>
      {error && <Problem text={error} retry={reload} />}
      {loading && <p className="muted">Yükleniyor…</p>}
      {r && (
        <>
          <div className="head detail">
            <h1 className="serif">{r.title}</h1>
            <p>
              <a href={r.comment_url.startsWith('https://github.com/') ? r.comment_url : `https://github.com/${r.repo}/pull/${r.pr_number}`}
                target="_blank" rel="noreferrer">{r.repo} #{r.pr_number}</a>, commit <code>{r.head_sha.slice(0, 7)}</code>, {day(r.created_at)} {time(r.created_at)}
            </p>
          </div>
          <dl className="meta">
            <div><dt>Durum</dt><dd className={r.status === 'done' ? '' : 'bad'}>{STATUS[r.status] ?? r.status}</dd></div>
            <div><dt>Model</dt><dd>{r.model || '–'}</dd></div>
            <div><dt>RAG bağlamı</dt><dd>{r.rag_parts === null ? 'Kullanılmadı' : `${r.rag_parts} parça`}</dd></div>
            <div><dt>Süre</dt><dd>{seconds(r.duration_s)}</dd></div>
            <div><dt>Doğrulamada elenen</dt><dd>{r.rejected_count} bulgu</dd></div>
          </dl>
          {r.summary && <p className="summary serif">{r.summary}</p>}
          {r.findings.length === 0 && <p className="empty-line">{r.status === 'done' ? 'Bu incelemede bulgu yok.' : 'Bu inceleme tamamlanmadığı için bulgu yok.'}</p>}
          {r.findings.length > 0 && (
            <>
              <div className="filter">
                <div className="chips" role="group" aria-label="Bulguları süz">
                  {chips(sorted).map(([key, label, n, color]) => (
                    <button key={key} className={`chip ${color}`} aria-pressed={filter === key} onClick={() => setFilter(key)}>{label} <span>{n}</span></button>
                  ))}
                </div>
                <button className="quiet" onClick={setAll}>{allOpen ? 'Hepsini kapat' : 'Hepsini aç'}</button>
              </div>
              <ul className="stream findings">
                {shown.map((f) => <FindingRow key={`${r.id}-${f.index}`} f={f} review={r} open={opened.has(f.index)} onToggle={() => toggle(f.index)} />)}
              </ul>
            </>
          )}
        </>
      )}
    </>
  )
}

export default function App() {
  const [signedIn, setSignedIn] = useState(Boolean(getToken()))
  const [rejected, setRejected] = useState(false)
  const id = useRoute()
  const leave = (wasRejected) => { setToken(''); setRejected(wasRejected); setSignedIn(false) }

  if (!signedIn) return <main><Login rejected={rejected} onLogin={(t) => { setToken(t); setRejected(false); setSignedIn(true) }} /></main>
  const onUnauthorized = () => leave(true)
  return (
    <>
      <header className="top"><a href="#/">PR İnceleme Paneli</a><button onClick={() => leave(false)}>Çıkış yap</button></header>
      <main>{id ? <ReviewDetail key={id} id={id} onUnauthorized={onUnauthorized} /> : <ReviewList onUnauthorized={onUnauthorized} />}</main>
    </>
  )
}
