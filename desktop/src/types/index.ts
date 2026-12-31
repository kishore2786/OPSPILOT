export type NavSection =
  | "overview"
  | "tickets"
  | "employees"
  | "assets"
  | "technicians"
  | "software"
  | "monitoring"
  | "reports"
  | "audit"
  | "settings";

export interface UserProfile {
  id: string;
  organization_id: string;
  organization_name: string;
  email: string;
  full_name: string;
  job_title?: string | null;
  phone?: string | null;
  theme_preference: "dark" | "light" | "system";
  is_active: boolean;
  must_change_password: boolean;
  roles: string[];
  permissions: string[];
  last_login_at?: string | null;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface Department {
  id: string;
  name: string;
  code: string;
  description?: string | null;
  head_name?: string | null;
  cost_center?: string | null;
  is_active: boolean;
  employee_count: number;
}

export interface Employee {
  id: string;
  employee_code: string;
  first_name: string;
  last_name: string;
  full_name: string;
  email: string;
  phone?: string | null;
  job_title: string;
  department_id?: string | null;
  department_name?: string | null;
  location?: string | null;
  manager_name?: string | null;
  hire_date?: string | null;
  status: string;
  notes?: string | null;
  version: number;
  assigned_assets_count: number;
  open_tickets_count: number;
  created_at: string;
  updated_at: string;
}

export interface Technician {
  id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  specialization: string;
  skills: string[];
  tier: string;
  availability_status: string;
  max_concurrent_tickets: number;
  active_tickets: number;
  resolved_count: number;
  avg_resolution_hours: number;
  utilization_percent: number;
  is_active: boolean;
}

export interface Asset {
  id: string;
  asset_tag: string;
  serial_number: string;
  name: string;
  hostname?: string | null;
  category: string;
  manufacturer?: string | null;
  model?: string | null;
  status: string;
  lifecycle_stage: string;
  condition: string;
  department_id?: string | null;
  department_name?: string | null;
  assigned_employee_id?: string | null;
  assigned_employee_name?: string | null;
  location?: string | null;
  operating_system?: string | null;
  cpu?: string | null;
  ram_gb?: number | null;
  storage_gb?: number | null;
  vendor?: string | null;
  purchase_date?: string | null;
  purchase_cost?: number | null;
  warranty_expiry?: string | null;
  notes?: string | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface MaintenanceRecord {
  id: string;
  asset_id: string;
  technician_name?: string | null;
  maintenance_type: string;
  title: string;
  description?: string | null;
  status: string;
  scheduled_date?: string | null;
  completed_date?: string | null;
  cost?: number | null;
  vendor?: string | null;
}

export interface SoftwareProduct {
  id: string;
  name: string;
  publisher: string;
  version_label: string;
  category: string;
  platform: string;
  is_approved: boolean;
  total_seats: number;
  assigned_seats: number;
  license_count: number;
  expiring_soon_count: number;
}

export interface SoftwareLicense {
  id: string;
  software_product_id: string;
  product_name: string;
  asset_name?: string | null;
  employee_name?: string | null;
  license_type: string;
  license_key_masked: string;
  seats: number;
  cost?: number | null;
  vendor?: string | null;
  expiry_date?: string | null;
  status: string;
}

export interface Ticket {
  id: string;
  ticket_number: string;
  title: string;
  description: string;
  category: string;
  priority: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  status: "OPEN" | "ASSIGNED" | "IN_PROGRESS" | "ON_HOLD" | "RESOLVED" | "CLOSED";
  source: string;
  requester_employee_id?: string | null;
  requester_name?: string | null;
  assigned_technician_id?: string | null;
  assigned_technician_name?: string | null;
  asset_id?: string | null;
  asset_tag?: string | null;
  sla_due_at?: string | null;
  sla_breached: boolean;
  resolution_notes?: string | null;
  version: number;
  created_at: string;
  updated_at: string;
}

export interface TicketDetail extends Ticket {
  comments: Array<{
    id: string;
    author_name: string;
    body: string;
    is_internal: boolean;
    created_at: string;
  }>;
  history: Array<{
    id: string;
    from_status?: string | null;
    to_status: string;
    changed_by_name: string;
    note?: string | null;
    created_at: string;
  }>;
  attachments: Array<{
    id: string;
    original_filename: string;
    content_type: string;
    size_bytes: number;
    created_at: string;
  }>;
}

export interface DeviceHealth {
  hostname: string;
  asset_id?: string | null;
  asset_tag?: string | null;
  operating_system: string;
  os_version?: string | null;
  agent_version: string;
  cpu_percent: number;
  ram_percent: number;
  ram_used_gb?: number | null;
  ram_total_gb?: number | null;
  disk_percent: number;
  disk_used_gb?: number | null;
  disk_total_gb?: number | null;
  uptime_seconds?: number | null;
  status: string;
  last_heartbeat: string;
  history: Array<{ timestamp: string; cpu: number; ram: number; disk: number }>;
}

export interface NotificationItem {
  id: string;
  title: string;
  message: string;
  category: string;
  severity: string;
  entity_type?: string | null;
  entity_id?: string | null;
  is_read: boolean;
  created_at: string;
}

export interface AuditLogItem {
  id: string;
  actor_email?: string | null;
  action: string;
  resource_type: string;
  resource_id?: string | null;
  outcome: string;
  ip_address?: string | null;
  details?: Record<string, unknown> | null;
  created_at: string;
}

export interface DashboardSummary {
  kpis: {
    total_employees: number;
    total_assets: number;
    total_tickets: number;
    open_tickets: number;
    pending_tickets: number;
    resolved_tickets: number;
    sla_breached: number;
    warranties_expiring_30d: number;
    licenses_expiring_30d: number;
    monitored_devices: number;
    healthy_devices: number;
  };
  ticket_trend: Array<{ date: string; created: number; resolved: number }>;
  asset_status_chart: Array<{ status: string; count: number }>;
  ticket_priority_chart: Array<{ priority: string; count: number }>;
  technician_workload: Array<{
    id: string;
    name: string;
    tier: string;
    availability: string;
    active_tickets: number;
    max_tickets: number;
    resolved_count: number;
  }>;
  recent_activity: Array<{
    id: string;
    action: string;
    actor: string;
    resource_type: string;
    resource_id?: string | null;
    outcome: string;
    created_at: string;
  }>;
}
