"use client"

import { usePathname, useRouter } from "next/navigation"
import { Gauge, SlidersHorizontal, Database, BrainCircuit, ShieldCheck, LogOut, CircleDot, MoveVertical, Timer } from "lucide-react"
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
} from "@/components/ui/sidebar"
import { Badge } from "@/components/ui/badge"
import { useAppStore } from "@/lib/store"
import type { UserRole } from "@/lib/sample-data"

interface NavItem {
  title: string
  href: string
  icon: React.ComponentType<{ className?: string }>
}

interface NavGroup {
  label: string
  items: NavItem[]
}

// Same items and role visibility as before; only grouped for scanning.
function getNavGroups(role: UserRole): NavGroup[] {
  const groups: NavGroup[] = [
    {
      label: "Analysis",
      items: [
        { title: "SLR Prediction", href: `/${role}/slr-prediction`, icon: Gauge },
        { title: "What-If Analysis", href: `/${role}/what-if`, icon: SlidersHorizontal },
        { title: "Deflection Prediction", href: `/${role}/deflection-prediction`, icon: MoveVertical },
        { title: "Endurance Prediction", href: `/${role}/endurance-prediction`, icon: Timer },
      ],
    },
  ]
  if (role === "admin" || role === "master") {
    groups.push({
      label: "Versioning",
      items: [
        { title: "Data Versioning", href: `/${role}/data-versioning`, icon: Database },
        { title: "Model Versioning", href: `/${role}/model-versioning`, icon: BrainCircuit },
      ],
    })
  }
  if (role === "master") {
    groups.push({
      label: "Administration",
      items: [{ title: "Master Dashboard", href: `/master/dashboard`, icon: ShieldCheck }],
    })
  }
  return groups
}

const ROLE_LABEL: Record<UserRole, string> = {
  user: "",
  admin: "Admin View",
  master: "Master View",
}

export function AppSidebar({ role }: { role: UserRole }) {
  const pathname = usePathname()
  const router = useRouter()
  const logout = useAppStore((s) => s.logout)
  const auth = useAppStore((s) => s.auth)
  const groups = getNavGroups(role)

  return (
    <Sidebar collapsible="icon">
      <SidebarHeader className="gap-0 border-b border-sidebar-border px-3 py-3">
        <div className="flex items-center gap-2.5 px-0.5">
          <div className="flex size-8 shrink-0 items-center justify-center rounded-md bg-[var(--ceat-blue)] text-white ring-1 ring-white/15">
            <CircleDot aria-hidden className="size-4.5 text-[var(--ceat-orange)]" />
          </div>
          <div className="flex min-w-0 flex-col group-data-[collapsible=icon]:hidden">
            <span className="truncate text-sm leading-tight font-semibold tracking-[-0.01em] text-sidebar-foreground">
              CEAT SLR Simulator
            </span>
            <span className="truncate text-[11px] leading-tight text-muted-foreground">AI-Driven SLR Prediction</span>
          </div>
        </div>
        {ROLE_LABEL[role] && (
          <Badge variant="outline" className="mt-2.5 w-fit group-data-[collapsible=icon]:hidden">
            {ROLE_LABEL[role]}
          </Badge>
        )}
      </SidebarHeader>
      <SidebarContent className="gap-0 py-1">
        {groups.map((group) => (
          <SidebarGroup key={group.label} className="py-1.5">
            <SidebarGroupLabel className="h-7 text-[11px] font-semibold tracking-[0.02em] text-muted-foreground">
              {group.label}
            </SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu className="gap-0.5">
                {group.items.map((item) => {
                  const active = pathname === item.href
                  return (
                    <SidebarMenuItem key={item.href}>
                      <SidebarMenuButton
                        isActive={active}
                        aria-current={active ? "page" : undefined}
                        tooltip={item.title}
                        onClick={() => router.push(item.href)}
                        className="relative cursor-pointer text-sidebar-foreground/85 before:absolute before:inset-y-1.5 before:left-0 before:w-[3px] before:rounded-r-sm before:bg-accent before:opacity-0 data-active:font-semibold data-active:text-sidebar-accent-foreground data-active:before:opacity-100"
                      >
                        <item.icon className="size-4" />
                        <span>{item.title}</span>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  )
                })}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        ))}
      </SidebarContent>
      <SidebarFooter className="border-t border-sidebar-border">
        <SidebarMenu>
          <SidebarMenuItem>
            <div className="flex items-center gap-2.5 px-2 py-1.5 group-data-[collapsible=icon]:hidden">
              <div
                aria-hidden
                className="flex size-7 shrink-0 items-center justify-center rounded-md bg-muted font-mono text-[11px] font-semibold text-foreground uppercase"
              >
                {auth?.username?.slice(0, 2)}
              </div>
              <div className="flex min-w-0 flex-col">
                <span className="truncate text-xs font-medium">{auth?.username}</span>
                <span className="truncate text-[11px] text-muted-foreground">
                  <span className="capitalize">{role}</span> account, {auth?.provider === "microsoft" ? "Microsoft SSO" : "demo sign-in"}
                </span>
              </div>
            </div>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <SidebarMenuButton
              onClick={async () => {
                const redirect = await logout()
                if (redirect.startsWith("/")) router.replace(redirect)
                else window.location.assign(redirect)
              }}
              tooltip="Sign out"
              className="cursor-pointer text-muted-foreground hover:text-foreground"
            >
              <LogOut className="size-4" />
              <span>Sign out</span>
            </SidebarMenuButton>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  )
}
