"use client"

// Master Admin account management backed by the API (persisted server-side, enforced on every request).

import { useCallback, useEffect, useState } from "react"
import { notifySessionExpired } from "./slr-model"
import type { UserRole } from "./sample-data"

export interface ServerAccount {
  account_id: string
  username: string
  display_name: string
  provider: "demo" | "microsoft"
  tier: UserRole
  status: "active" | "revoked"
  created_at: string
  last_seen: string
}

export interface TierAuditEntry {
  id: number
  ts: string
  actor_id: string
  actor_name: string
  target_id: string
  target_name: string
  action: "provisioned" | "tier_changed" | "access_revoked" | "access_restored"
  previous_value: string | null
  new_value: string | null
}

const BASE = "/api/backend/accounts"

async function call<T>(url: string, init?: RequestInit): Promise<{ ok: true; data: T } | { ok: false; error: string }> {
  try {
    const res = await fetch(url, { cache: "no-store", ...init })
    if (res.status === 401) notifySessionExpired()
    const body = await res.json().catch(() => null)
    if (!res.ok) return { ok: false, error: typeof body?.detail === "string" ? body.detail : `Request failed (${res.status})` }
    return { ok: true, data: body as T }
  } catch {
    return { ok: false, error: "The SLR API is not reachable." }
  }
}

export function useServerAccounts() {
  const [accounts, setAccounts] = useState<ServerAccount[]>([])
  const [audit, setAudit] = useState<TierAuditEntry[]>([])
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)

  const reload = useCallback(async () => {
    const [a, l] = await Promise.all([call<ServerAccount[]>(BASE), call<TierAuditEntry[]>(`${BASE}/audit`)])
    if (a.ok) setAccounts(a.data)
    if (l.ok) setAudit(l.data)
    setError(a.ok ? null : a.error)
    setLoading(false)
  }, [])

  useEffect(() => {
    void reload()
  }, [reload])

  const update = useCallback(
    async (accountId: string, field: "tier" | "status", value: string) => {
      const r = await call<ServerAccount>(`${BASE}/${encodeURIComponent(accountId)}/${field}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ [field]: value }),
      })
      await reload()
      return r
    },
    [reload],
  )

  return {
    accounts,
    audit,
    error,
    loading,
    reload,
    setTier: (id: string, tier: UserRole) => update(id, "tier", tier),
    setStatus: (id: string, status: "active" | "revoked") => update(id, "status", status),
  }
}
