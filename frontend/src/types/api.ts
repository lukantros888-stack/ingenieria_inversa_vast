export type NavTab = 'marketplace' | 'instances' | 'machines' | 'billing';

export interface User {
  id: number;
  username: string;
  email: string;
  credit: number;
  total_spend: number;
  is_host: boolean;
  spend_rate_per_hour: number;
  created_at: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Template {
  id: number;
  slug: string;
  name: string;
  description: string;
  docker_image: string;
  tag: string;
  default_disk_gb: number;
  recommended_ports: string;
  env_defaults: string;
  onstart_cmd: string;
  runtype: string;
  category: string;
}

export interface Offer {
  id: number;
  machine_id: number;
  host_id: number;
  hostname: string;
  gpu_name: string;
  num_gpus: number;
  gpu_ram_mb: number;
  gpu_total_ram_mb: number;
  cpu_name: string;
  cpu_cores: number;
  cpu_ram_mb: number;
  disk_space_gb: number;
  inet_up_mbps: number;
  inet_down_mbps: number;
  geolocation: string;
  cuda_version: number;
  reliability: number;
  verified: boolean;
  dph_base: number;
  storage_cost_gb_month: number;
  storage_dph: number;
  dph_total: number;
  dph_per_gpu: number;
  score: number;
  rentable: boolean;
  rented: boolean;
}

export interface OfferListResponse {
  offers: Offer[];
  total: number;
  gpu_models: string[];
}

export interface Instance {
  id: number;
  user_id: number;
  offer_id: number;
  template_id: number;
  label: string | null;
  docker_image: string;
  template_name: string;
  runtype: string;
  hostname: string;
  gpu_name: string;
  num_gpus: number;
  gpu_ram_mb: number;
  geolocation: string;
  allocated_storage_gb: number;
  disk_gb: number;
  dph_base: number;
  storage_dph: number;
  dph_total: number;
  status: 'running' | 'stopped' | 'destroyed';
  total_cost: number;
  ssh_host: string;
  ssh_port: number;
  jupyter_url: string | null;
  stopped_reason: string | null;
  created_at: string;
  last_billed_at: string | null;
}

export interface InstanceLogs {
  instance_id: number;
  status: string;
  docker_image: string;
  gpu_summary: string;
  generated_at: string;
  nvidia_smi: string;
  logs: string;
  lines: string[];
}

export interface Machine {
  id: number;
  host_id: number;
  hostname: string;
  gpu_name: string;
  num_gpus: number;
  gpu_ram_mb: number;
  cpu_name: string;
  cpu_cores: number;
  cpu_ram_mb: number;
  disk_space_gb: number;
  inet_up_mbps: number;
  inet_down_mbps: number;
  geolocation: string;
  cuda_version: number;
  reliability: number;
  verified: boolean;
  is_online: boolean;
  offer_id: number | null;
  dph_base: number | null;
  storage_cost_gb_month: number | null;
  rentable: boolean;
  rented: boolean;
  total_earnings: number;
  active_instances_count: number;
  created_at: string;
}

export interface MachineCreatePayload {
  hostname: string;
  gpu_name: string;
  num_gpus: number;
  gpu_ram_mb: number;
  cpu_name: string;
  cpu_cores: number;
  cpu_ram_mb: number;
  disk_space_gb: number;
  inet_up_mbps: number;
  inet_down_mbps: number;
  geolocation: string;
  cuda_version: number;
  reliability: number;
  verified: boolean;
  dph_base: number;
  storage_cost_gb_month: number;
}

export interface BillingTransaction {
  id: number;
  user_id: number;
  instance_id: number | null;
  kind: 'topup' | 'usage_charge' | 'host_earning';
  amount: number;
  balance_after: number;
  description: string;
  created_at: string;
}

export interface BillingSummary {
  credit: number;
  total_spend: number;
  spend_rate: number;
  spend_rate_per_hour: number;
  running_instances_count: number;
  billing_interval_seconds: number;
  transactions: BillingTransaction[];
}

export interface BillingTransactionsResponse {
  credit: number;
  total_spend: number;
  spend_rate: number;
  spend_rate_per_hour: number;
  running_instances_count: number;
  billing_interval_seconds: number;
  total_transactions: number;
  transactions: BillingTransaction[];
}

export interface TopUpResponse {
  success: boolean;
  amount_added: number;
  credit: number;
  total_spend: number;
  spend_rate: number;
  transaction: BillingTransaction;
  user: User;
}
