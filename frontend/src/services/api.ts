import { useEffect, useState } from 'react'

type Query<T> = { data: T | null; loading: boolean; error: string | null }
const root = '/api/v1'

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(root + path, options)
  if (response.status === 401) {
    const landing = new URL('/login', window.location.origin)
    landing.searchParams.set('next', window.location.pathname)
    window.location.assign(landing)
  }
  if (!response.ok) {
    const payload = await response.json().catch(() => null)
    const message = payload?.error?.message || ('Request failed (' + response.status + ')')
    const details = payload?.error?.details as { field?: string; message?: string }[] | undefined
    const fields = details?.map(({ field, message }) => [field?.replace(/^body\.?/, ''), message].filter(Boolean).join(' · '))
    throw new Error(fields?.length ? message + '. ' + fields.join('. ') : message)
  }
  return response.json() as Promise<T>
}

export function useApi<T>(path: string | null): Query<T> {
  const [query, setQuery] = useState<Query<T>>({ data: null, loading: !!path, error: null })
  useEffect(() => {
    if (!path) return
    const controller = new AbortController()
    setQuery({ data: null, loading: true, error: null })
    api<T>(path, { signal: controller.signal })
      .then(data => setQuery({ data, loading: false, error: null }))
      .catch(reason => {
        if (!controller.signal.aborted) setQuery({ data: null, loading: false, error: String(reason.message) })
      })
    return () => controller.abort()
  }, [path])
  return query
}

export function saveCsv(filename: string, rows: (string | number)[][]) {
  const csv = rows.map(row => row.map(cell => '"' + String(cell).replaceAll('"', '""') + '"').join(',')).join('\r\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
