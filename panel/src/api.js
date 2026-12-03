// Anahtar yalnızca bu sekmede tutulur (sessionStorage); sekme kapanınca silinir.
const KEY = 'panel-token'

export const getToken = () => sessionStorage.getItem(KEY) || ''
export const setToken = (t) => (t ? sessionStorage.setItem(KEY, t) : sessionStorage.removeItem(KEY))

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

export async function api(path, { signal, method = 'GET', body } = {}) {
  const headers = { Authorization: `Bearer ${getToken()}` }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, signal, body: body === undefined ? undefined : JSON.stringify(body) })
  } catch (e) {
    if (e.name === 'AbortError') throw e
    throw new ApiError(0, 'Sunucuya ulaşılamadı')
  }
  if (!res.ok) {
    const info = await res.json().catch(() => ({}))
    throw new ApiError(res.status, typeof info.detail === 'string' ? info.detail : `Hata ${res.status}`)
  }
  return res.json()
}
