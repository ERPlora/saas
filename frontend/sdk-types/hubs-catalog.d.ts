// hubs (hubs/schemas/): the business types and the plans on sale.

/** `hubs.BusinessTypeListIn`. */
export interface BusinessTypeListIn {
  sector?: string;
}

/** `hubs.SectorRefOut`. */
export interface SectorRefOut {
  code: string;
  name: string;
}

/** `hubs.BusinessTypeOut`: a business type in the caller's language. */
export interface BusinessTypeOut {
  code: string;
  name: string;
  description: string;
  icon: string;
  color: string;
  sector: SectorRefOut | null;
  vertical: string;
  /** The name as it reads after «your» («IT services company»), "" when staff have not written it. */
  phrase: string;
  updated_at: string;
}

/** `hubs.BusinessTypeListOut`. */
export interface BusinessTypeListOut {
  business_types: BusinessTypeOut[];
}

/** `hubs.PlanOut`: a plan on sale; prices net (VAT excluded), in euros, as decimal strings. */
export interface PlanOut {
  slug: string;
  name: string;
  description: string;
  price_monthly: string;
  price_annual: string;
  features: string[];
  featured_label: string;
  /** 0 = unlimited. */
  max_users: number;
  /** 0 = unlimited. */
  max_devices: number;
  trial_period_days: number;
  has_trial: boolean;
  support_level_label: string;
  included_level_label: string;
  /** How much room the plan has, relative to the full tier («Basic, for one device», «Double»…). */
  resources_label: string;
  /** Requests to the AI assistant the plan includes each month (one request = one message); 0 = none. */
  assistant_messages_per_month: number;
  /** Replies the AI agent may give for the business each month, its own quota apart from the assistant's; 0 = no agent. */
  agent_replies_per_month: number;
  /** Apps the business may choose to turn on at once, the ones they require aside; 0 = no limit, also for a cap the
   * catalogue does not reach. */
  max_apps: number;
  /** The same cap in words: its number, or «Unlimited». */
  max_apps_label: string;
  /** Whether every app of the catalogue is within reach, so there is no limit to tell. */
  all_apps_at_once: boolean;
  /** Whether the business's public website may go on a domain of its own (HUBS-F17); never the app. */
  includes_custom_domain: boolean;
  upgrade_only: boolean;
  internal_only: boolean;
}

/** `hubs.AgentLevelOut`: a capacity level of the agent on sale, in net euros a month. */
export interface AgentLevelOut {
  replies_per_month: number;
  price_monthly: string;
}

/** `hubs.PlanListOut`. */
export interface PlanListOut {
  signup_trial_days: number;
  cheapest_slug: string | null;
  plans: PlanOut[];
  agent_levels: AgentLevelOut[];
}

declare module '@erplora/ui/sdk' {
  interface Operations {
    'hubs.business_type.list': { input: BusinessTypeListIn | undefined; output: BusinessTypeListOut };
    'hubs.plan.list': { input: Record<string, never> | undefined; output: PlanListOut };
  }
}
