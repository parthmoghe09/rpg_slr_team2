"use client"

import { useState } from "react"
import { useRouter } from "next/navigation"
import {
  ArrowRight,
  BrainCircuit,
  CircleCheck,
  Database,
  KeyRound,
  LogIn,
  Power,
  RotateCcw,
  ShieldAlert,
  Sigma,
  Unplug,
  UserPlus,
} from "lucide-react"
import { SiteHeader } from "@/components/site-header"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { ScrollArea } from "@/components/ui/scroll-area"
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog"
import { useAppStore } from "@/lib/store"
import type { AuditEntry, UserRole } from "@/lib/sample-data"
import { formatDateTime } from "@/lib/model-display"
import { useServerAccounts, type ServerAccount } from "@/lib/accounts"
import { useProjectModels } from "@/lib/project-catalog"
import { ProductionModels } from "@/components/production-models"
import { toast } from "sonner"

const CATEGORY: Record<AuditEntry["category"], { label: string; Icon: typeof LogIn }> = {
  auth: { label: "Sign-in", Icon: LogIn },
  feature: { label: "Feature", Icon: Sigma },
  dataset: { label: "Dataset", Icon: Database },
  model: { label: "Model", Icon: BrainCircuit },
  access: { label: "Access", Icon: ShieldAlert },
  provision: { label: "Provisioning", Icon: UserPlus },
}

const TIER_LABEL: Record<UserRole, string> = { user: "User", admin: "Admin", master: "Master Admin" }

const AUDIT_ACTION: Record<string, string> = {
  provisioned: "Account Provisioned",
  tier_changed: "Tier Changed",
  access_revoked: "Access Revoked",
  access_restored: "Access Restored",
}

function Readout({ label, children, sub }: { label: string; children: React.ReactNode; sub?: React.ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1 px-5 py-4">
      <dt className="text-xs font-medium text-muted-foreground">{label}</dt>
      <dd className="min-w-0 text-foreground">{children}</dd>
      {sub && <dd className="text-[11px] text-muted-foreground">{sub}</dd>}
    </div>
  )
}

export function MasterDashboardView() {
  const router = useRouter()
  const auditLog = useAppStore((s) => s.auditLog)
  const telemetry = useAppStore((s) => s.telemetry)
  const backendStatus = useAppStore((s) => s.backendStatus)
  const auth = useAppStore((s) => s.auth)
  const datasets = useAppStore((s) => s.datasets)
  const storeModels = useAppStore((s) => s.models)
  const { models: projectModels, error: projectError } = useProjectModels()
  const { accounts, audit, error: accountsError, loading, setTier, setStatus } = useServerAccounts()
  const [pending, setPending] = useState<{ account: ServerAccount; tier?: UserRole; status?: "active" | "revoked" } | null>(null)
  const [busy, setBusy] = useState(false)

  const activeAccounts = accounts.filter((d) => d.status === "active").length
  const roleCounts = {
    user: accounts.filter((d) => d.tier === "user").length,
    admin: accounts.filter((d) => d.tier === "admin").length,
    master: accounts.filter((d) => d.tier === "master").length,
  }
  const activeMasters = accounts.filter((d) => d.tier === "master" && d.status === "active").length
  const isLastMaster = (a: ServerAccount) => a.tier === "master" && a.status === "active" && activeMasters <= 1

  async function confirmChange() {
    if (!pending) return
    setBusy(true)
    const r = pending.tier
      ? await setTier(pending.account.account_id, pending.tier)
      : await setStatus(pending.account.account_id, pending.status!)
    setBusy(false)
    setPending(null)
    if (r.ok) toast.success(pending.tier ? `${pending.account.username} is now ${TIER_LABEL[pending.tier]}` : `Access ${pending.status === "revoked" ? "revoked" : "restored"} for ${pending.account.username}`)
    else toast.error("Change not applied", { description: r.error })
  }

  // Server tier/access events (persisted) merged with this browser's activity log, newest first.
  const serverEvents = audit.map((e) => ({
    id: `srv-${e.id}`,
    timestamp: e.ts,
    actor: e.actor_name,
    action: AUDIT_ACTION[e.action] ?? e.action,
    details:
      e.action === "provisioned"
        ? `${e.target_name} provisioned with the ${TIER_LABEL[(e.new_value ?? "user") as UserRole]} tier`
        : e.action === "tier_changed"
          ? `${e.target_name}: ${TIER_LABEL[(e.previous_value ?? "user") as UserRole]} to ${TIER_LABEL[(e.new_value ?? "user") as UserRole]}`
          : `${e.target_name}: access ${e.new_value === "revoked" ? "revoked" : "restored"}`,
    category: (e.action === "provisioned" ? "provision" : "access") as AuditEntry["category"],
    server: true,
  }))
  const timeline = [...serverEvents, ...auditLog.map((e) => ({ ...e, server: false }))].sort((x, y) =>
    y.timestamp.localeCompare(x.timestamp),
  )

  const online = backendStatus !== "offline" && telemetry !== null
  const slr = storeModels.find((m) => m.isSelected)
  // Endurance has two models behind one pane, so predictions are counted once per pane.
  const served = new Map(projectModels?.map((m) => [m.pane, m.predictionsServed]))
  const totalServed = (telemetry?.totalPredictionsServed ?? 0) + [...served.values()].reduce((a, b) => a + b, 0)
  const totalModels = (projectModels?.length ?? 0) + 1
  const availableModels = (projectModels?.filter((m) => m.artifact === "verified").length ?? 0) + (telemetry?.modelLoaded ? 1 : 0)

  return (
    <div className="flex flex-1 flex-col">
      <SiteHeader title="Master Dashboard" description="Models, data, accounts and audit" showServingStatus={false} />
      <div className="mx-auto flex w-full max-w-[1600px] flex-1 flex-col gap-5 p-4 md:p-6">
        {/* System status across all prediction tasks */}
        <Card className="gap-0 py-0">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b px-5 py-3">
            <h2 className="text-[15px] font-semibold tracking-[-0.005em]">Platform status</h2>
            <div className="flex items-center gap-1.5">
              <Button size="sm" variant="ghost" onClick={() => router.push("/master/model-versioning")}>
                Model registry
                <ArrowRight className="size-3.5" />
              </Button>
              <Button size="sm" variant="ghost" onClick={() => router.push("/master/data-versioning")}>
                Datasets
                <ArrowRight className="size-3.5" />
              </Button>
            </div>
          </div>
          <dl className="grid grid-cols-1 divide-y divide-border sm:grid-cols-2 sm:divide-x lg:grid-cols-4 lg:divide-y-0">
            <Readout label="Prediction API">
              {online ? (
                <span className="flex items-center gap-1.5 text-sm font-semibold">
                  <CircleCheck aria-hidden className="size-4 text-primary" />
                  Online
                </span>
              ) : (
                <span className="flex items-center gap-1.5 text-sm font-semibold">
                  <Unplug aria-hidden className="size-4 text-destructive" />
                  {backendStatus === "checking" ? "Checking" : "Offline"}
                </span>
              )}
            </Readout>
            <Readout label="Production models" sub="Loaded or file checksum verified">
              <span className="font-mono text-2xl leading-none font-semibold tabular-nums">
                {projectModels && telemetry ? `${availableModels} of ${totalModels}` : "n/a"}
              </span>
            </Readout>
            <Readout label="Predictions served" sub="All panes, since the API process started">
              <span className="font-mono text-2xl leading-none font-semibold tabular-nums">
                {telemetry ? totalServed.toLocaleString("en-US") : "n/a"}
              </span>
            </Readout>
            <Readout label="Datasets" sub="SLR, deflection and endurance">
              <span className="font-mono text-2xl leading-none font-semibold tabular-nums">{datasets.length}</span>
            </Readout>
          </dl>
        </Card>

        <ProductionModels slr={slr} telemetry={telemetry} projectModels={projectModels} error={projectError} />

        <div className="grid items-start gap-5 lg:grid-cols-3">
          {/* Identity directory: accounts and tiers persisted by the API */}
          <Card className="gap-0 py-0 lg:col-span-2">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b px-4 py-3">
              <div className="flex items-center gap-2">
                <KeyRound aria-hidden className="size-4 text-muted-foreground" />
                <div className="flex flex-col gap-0.5">
                  <h2 className="text-[15px] font-semibold tracking-[-0.005em]">Identity directory</h2>
                  <p className="text-xs text-muted-foreground">Assign access tiers for demo and Microsoft accounts</p>
                </div>
              </div>
              <dl className="flex items-center gap-4 text-xs">
                <div className="flex items-baseline gap-1.5">
                  <dt className="text-muted-foreground">Active accounts</dt>
                  <dd className="font-mono font-semibold tabular-nums">{activeAccounts}</dd>
                </div>
                <div className="flex items-baseline gap-1.5">
                  <dt className="text-muted-foreground">User / Admin / Master</dt>
                  <dd className="font-mono font-semibold tabular-nums">
                    {roleCounts.user} / {roleCounts.admin} / {roleCounts.master}
                  </dd>
                </div>
              </dl>
            </div>
            {accountsError && (
              <p role="alert" className="border-b px-4 py-2 text-xs text-destructive">
                {accountsError}
              </p>
            )}
            <ScrollArea className="h-72">
              <Table>
                <TableHeader className="sticky top-0 z-10 bg-card">
                  <TableRow className="hover:bg-transparent">
                    <TableHead className="pl-4">Account</TableHead>
                    <TableHead>Tier</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Last seen</TableHead>
                    <TableHead className="pr-4 text-right">Access</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {loading && (
                    <TableRow className="hover:bg-transparent">
                      <TableCell colSpan={5} className="py-8 text-center text-xs text-muted-foreground">
                        Loading accounts
                      </TableCell>
                    </TableRow>
                  )}
                  {accounts.map((d) => {
                    const self = d.username === auth?.username
                    return (
                      <TableRow key={d.account_id}>
                        <TableCell className="pl-4">
                          <div className="flex min-w-0 flex-col gap-0.5">
                            <span className="truncate font-mono text-xs font-medium">
                              {d.username}
                              {self && <span className="ml-1.5 font-sans text-[11px] font-normal text-muted-foreground">(you)</span>}
                            </span>
                            <span className="text-[11px] text-muted-foreground">
                              {d.provider === "microsoft" ? "Microsoft SSO" : "Demo account"}
                            </span>
                          </div>
                        </TableCell>
                        <TableCell>
                          <Select
                            value={d.tier}
                            onValueChange={(v) => {
                              if (v && v !== d.tier) setPending({ account: d, tier: v as UserRole })
                            }}
                            disabled={d.status !== "active"}
                          >
                            <SelectTrigger size="sm" className="w-36" aria-label={`Access tier for ${d.username}`}>
                              <SelectValue>{TIER_LABEL[d.tier]}</SelectValue>
                            </SelectTrigger>
                            <SelectContent>
                              {(["user", "admin", "master"] as const).map((t) => (
                                <SelectItem key={t} value={t} disabled={t !== "master" && isLastMaster(d)}>
                                  {TIER_LABEL[t]}
                                </SelectItem>
                              ))}
                            </SelectContent>
                          </Select>
                        </TableCell>
                        <TableCell>
                          <Badge variant={d.status === "active" ? "secondary" : "destructive"} className="capitalize">
                            {d.status}
                          </Badge>
                        </TableCell>
                        <TableCell className="text-xs text-muted-foreground">{formatDateTime(d.last_seen)}</TableCell>
                        <TableCell className="pr-4 text-right">
                          {d.status === "active" ? (
                            <Button
                              size="icon"
                              variant="ghost"
                              className="size-7 text-destructive hover:bg-destructive/10 hover:text-destructive"
                              title={isLastMaster(d) ? "The last active Master Admin cannot be revoked" : "Kill switch"}
                              aria-label={`Revoke access for ${d.username}`}
                              disabled={isLastMaster(d)}
                              onClick={() => setPending({ account: d, status: "revoked" })}
                            >
                              <Power className="size-3.5" />
                            </Button>
                          ) : (
                            <Button size="sm" variant="ghost" onClick={() => setPending({ account: d, status: "active" })}>
                              <RotateCcw className="size-3.5" />
                              Restore
                            </Button>
                          )}
                        </TableCell>
                      </TableRow>
                    )
                  })}
                </TableBody>
              </Table>
            </ScrollArea>
          </Card>

          {/* How accounts are provisioned */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <UserPlus aria-hidden className="size-4 text-muted-foreground" />
                Account provisioning
              </CardTitle>
              <CardDescription>Automatic on first sign-in</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3 text-xs text-muted-foreground">
              <p>
                Every account that signs in for the first time, with Microsoft or a demo login, is created with the{" "}
                <span className="font-medium text-foreground">User</span> tier.
              </p>
              <p>
                Only a Master Admin can change a tier here. Changes are stored on the server and apply to the account&apos;s next
                request, on any browser or device.
              </p>
              <p>Microsoft roles, groups and e-mail addresses never change an assigned tier.</p>
            </CardContent>
          </Card>
        </div>

        {/* Audit trail */}
        <Card className="gap-0 py-0">
          <div className="flex items-center gap-2 border-b px-4 py-3">
            <ShieldAlert aria-hidden className="size-4 text-muted-foreground" />
            <div className="flex flex-col gap-0.5">
              <h2 className="text-[15px] font-semibold tracking-[-0.005em]">Live audit trail</h2>
              <p className="text-xs text-muted-foreground">Tier and access changes are recorded on the server; other activity in this browser</p>
            </div>
          </div>
          <ScrollArea className="h-80">
            <ol className="flex flex-col">
              {timeline.map((entry) => {
                const cat = CATEGORY[entry.category] ?? { label: entry.category, Icon: ShieldAlert }
                return (
                  <li
                    key={entry.id}
                    className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-3 gap-y-0.5 border-b border-border px-4 py-2.5 last:border-b-0 sm:grid-cols-[8.5rem_auto_minmax(0,1fr)]"
                  >
                    <time dateTime={entry.timestamp} className="col-span-2 font-mono text-[11px] text-muted-foreground tabular-nums sm:col-span-1 sm:pt-0.5">
                      {formatDateTime(entry.timestamp)}
                    </time>
                    <Badge variant={entry.category === "access" ? "destructive" : "secondary"} className="mt-0.5 w-[6.5rem] justify-start">
                      <cat.Icon aria-hidden />
                      {cat.label}
                    </Badge>
                    <div className="flex min-w-0 flex-col gap-0.5">
                      <p className="text-sm font-medium">
                        {entry.action}
                        <span className="ml-2 font-mono text-[11px] font-normal text-muted-foreground">{entry.actor}</span>
                        {!entry.server && <span className="ml-2 text-[11px] font-normal text-muted-foreground">this browser</span>}
                      </p>
                      <p className="text-xs break-words text-muted-foreground">{entry.details}</p>
                    </div>
                  </li>
                )
              })}
            </ol>
          </ScrollArea>
        </Card>

        <AlertDialog open={pending !== null} onOpenChange={(o) => !o && !busy && setPending(null)}>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>
                {pending?.tier
                  ? `Change ${pending.account.username} to ${TIER_LABEL[pending.tier]}?`
                  : pending?.status === "revoked"
                    ? `Revoke access for ${pending?.account.username}?`
                    : `Restore access for ${pending?.account.username}?`}
              </AlertDialogTitle>
              <AlertDialogDescription>
                {pending?.tier
                  ? `Current tier: ${TIER_LABEL[pending.account.tier]}. The new tier applies to this account's next request and is recorded in the audit trail.`
                  : pending?.status === "revoked"
                    ? "The account is blocked from every API request immediately and is signed out on its next page load."
                    : "The account can sign in again with its current tier."}
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel disabled={busy}>Cancel</AlertDialogCancel>
              <AlertDialogAction
                variant={pending?.status === "revoked" ? "destructive" : "default"}
                disabled={busy}
                onClick={() => void confirmChange()}
              >
                {busy ? "Applying..." : "Confirm"}
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>

        <p className="text-xs text-muted-foreground">
          Accounts, tiers and access status are stored by the SLR API and enforced on every API request. The activity
          entries marked &quot;this browser&quot; are kept in this browser only.
        </p>
      </div>
    </div>
  )
}
