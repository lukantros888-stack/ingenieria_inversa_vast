import type {
  AuthResponse,
  BillingSummary,
  BillingTransactionsResponse,
  Instance,
  InstanceLogs,
  Machine,
  MachineCreatePayload,
  OfferListResponse,
  Template,
  TopUpResponse,
  User,
} from '../types/api';

const API_BASE = import.meta.env.VITE_API_URL || '';
const TOKEN_STORAGE_KEY = 'computegrid_token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(options.headers as Record<string, string> | undefined),
  };

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Error HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      if (typeof errBody?.detail === 'string') {
        message = errBody.detail;
      } else if (typeof errBody?.msg === 'string') {
        message = errBody.msg;
      }
    } catch {
      // keep default message
    }
    if (res.status === 401) {
      setStoredToken(null);
    }
    throw new ApiError(res.status, message);
  }

  return res.json() as Promise<T>;
}

export const api = {
  register(username: string, email: string, password: string): Promise<AuthResponse> {
    return apiFetch<AuthResponse>('/api/v1/auth/register', {
      method: 'POST',
      body: JSON.stringify({ username, email, password }),
    });
  },

  login(usernameOrEmail: string, password: string): Promise<AuthResponse> {
    return apiFetch<AuthResponse>('/api/v1/auth/login', {
      method: 'POST',
      body: JSON.stringify({ username_or_email: usernameOrEmail, password }),
    });
  },

  getMe(): Promise<User> {
    return apiFetch<User>('/api/v1/users/me');
  },

  getTemplates(): Promise<Template[]> {
    return apiFetch<Template[]>('/api/v1/templates');
  },

  getOffers(params: {
    gpuName?: string;
    numGpus?: number | null;
    onlyVerified?: boolean;
    allocatedStorage?: number;
    sortBy?: string;
  }): Promise<OfferListResponse> {
    const qs = new URLSearchParams();
    if (params.gpuName && params.gpuName !== 'all') {
      qs.set('gpu_name', params.gpuName);
    }
    if (params.numGpus !== null && params.numGpus !== undefined) {
      qs.set('num_gpus', String(params.numGpus));
    }
    if (params.onlyVerified) {
      qs.set('only_verified', 'true');
    }
    if (params.allocatedStorage) {
      qs.set('allocated_storage', String(params.allocatedStorage));
    }
    if (params.sortBy) {
      qs.set('sort_by', params.sortBy);
    }
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return apiFetch<OfferListResponse>(`/api/v1/offers${suffix}`);
  },

  getInstances(): Promise<Instance[]> {
    return apiFetch<Instance[]>('/api/v1/instances');
  },

  createInstance(payload: {
    offer_id: number;
    template_id: number;
    disk_gb: number;
    label?: string;
  }): Promise<Instance> {
    return apiFetch<Instance>('/api/v1/instances', {
      method: 'POST',
      body: JSON.stringify({
        offer_id: payload.offer_id,
        template_id: payload.template_id,
        disk_gb: payload.disk_gb,
        allocated_storage_gb: payload.disk_gb,
        label: payload.label,
      }),
    });
  },

  getInstanceLogs(instanceId: number, tail = 150): Promise<InstanceLogs> {
    return apiFetch<InstanceLogs>(`/api/v1/instances/${instanceId}/logs?tail=${tail}`);
  },

  updateInstanceState(
    instanceId: number,
    payload: { status?: 'running' | 'stopped'; label?: string }
  ): Promise<Instance> {
    return apiFetch<Instance>(`/api/v1/instances/${instanceId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  destroyInstance(instanceId: number): Promise<{ success: boolean; msg: string }> {
    return apiFetch<{ success: boolean; msg: string }>(`/api/v1/instances/${instanceId}`, {
      method: 'DELETE',
    });
  },

  getMachines(): Promise<Machine[]> {
    return apiFetch<Machine[]>('/api/v1/machines');
  },

  publishMachine(payload: MachineCreatePayload): Promise<Machine> {
    return apiFetch<Machine>('/api/v1/machines', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  updateMachine(
    machineId: number,
    payload: { dph_base?: number; rentable?: boolean; is_online?: boolean }
  ): Promise<Machine> {
    return apiFetch<Machine>(`/api/v1/machines/${machineId}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  },

  deleteMachine(machineId: number): Promise<{ success: boolean; msg: string }> {
    return apiFetch<{ success: boolean; msg: string }>(`/api/v1/machines/${machineId}`, {
      method: 'DELETE',
    });
  },

  getBillingSummary(): Promise<BillingSummary> {
    return apiFetch<BillingSummary>('/api/v1/billing/summary');
  },

  getBillingTransactions(kind?: string, limit = 100): Promise<BillingTransactionsResponse> {
    const qs = new URLSearchParams({ limit: String(limit) });
    if (kind && kind !== 'all') {
      qs.set('kind', kind);
    }
    return apiFetch<BillingTransactionsResponse>(`/api/v1/billing/transactions?${qs.toString()}`);
  },

  topUpCredits(amount: number): Promise<TopUpResponse> {
    return apiFetch<TopUpResponse>('/api/v1/billing/topup', {
      method: 'POST',
      body: JSON.stringify({ amount }),
    });
  },

  triggerBillingTick(): Promise<{
    success: boolean;
    billed_instances: number;
    stopped_instances: number;
    total_charged: number;
  }> {
    return apiFetch('/api/v1/billing/tick', {
      method: 'POST',
    });
  },
};
