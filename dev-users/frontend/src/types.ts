export interface User {
  id: string;
  username: string;
  email: string;
  full_name: string;
  user_type: 'greenrich' | 'customer';
  customer_id: string | null;
  customer_name: string | null;
  job_title: string;
  is_active: boolean;
  is_superuser: boolean;
  created_at: string;
}

export interface ProductSystem {
  id: string;
  code: string;
  name: string;
  description: string;
  service_url: string;
  is_active: boolean;
}

export interface Role {
  id: string;
  name: string;
  scope: 'owner' | 'project' | 'both';
  description: string;
  permissions: string[];
}

export interface Permission {
  id: string;
  code: string;
  system_code: string;
  description: string;
}

export interface OwnerSystemAssignment {
  id: string;
  user_id: string;
  username: string;
  full_name: string;
  system_id: string;
  system_code: string;
  system_name: string;
  role_id: string;
  role_name: string;
  effective_permissions: string[];
  assigned_by: string;
}

export interface OwnerCustomerAssignment {
  id: string;
  user_id: string;
  username: string;
  full_name: string;
  customer_id: string;
  customer_code: string;
  customer_name: string;
  role_id: string;
  role_name: string;
  effective_permissions: string[];
  assigned_by: string;
}

export interface Customer {
  id: string;
  code: string;
  name: string;
  contact_email: string;
  contact_phone: string;
  is_active: boolean;
}

export interface Project {
  id: string;
  customer_id: string;
  customer_name: string;
  code: string;
  site_key: string;
  name: string;
  location: string;
  system_codes: string[];
  is_active: boolean;
}

export interface ProjectMember {
  id: string;
  project_id: string;
  project_name: string;
  project_code: string;
  user_id: string;
  username: string;
  full_name: string;
  user_type: string;
  role_id: string;
  role_name: string;
  effective_permissions: string[];
  assigned_by: string;
}

export interface AuditLog {
  id: string;
  actor_username: string;
  action: string;
  target_type: string;
  target_id: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface AccessCheckResult {
  allowed: boolean;
  reason: string;
  effective_permissions: string[];
}
