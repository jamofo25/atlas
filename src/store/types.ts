export interface BrandConfig {
  company: string;
  short: string;
  prefix: string;
  org: string;
  brandColor: string;
  logo: string | null;       // data URL
  logoFilename: string | null;
}

export interface TeamMember {
  id: string;
  name: string;
  email: string;
  role: 'lead' | 'consultant' | 'technical';
  netsuiteAccess: boolean;
  clients: string[];
  reportsTo: string;
}

export interface GuardrailConfig {
  guardTools: { emailSend: boolean; calendarWrite: boolean; smartsheetWrite: boolean; teamsPost: boolean; nsDelete: boolean };
  guardNetwork: { enabled: boolean; allowedHosts: string[] };
  guardGit: { enabled: boolean; protectedBranches: string[]; forcePush: boolean };
  guardAuth: boolean;
  guardWorkspace: boolean;
  guardClients: boolean;
  auditLog: boolean;
}

export interface TemplateStatus {
  id: string;
  name: string;
  filename: string;
  status: 'not-reviewed' | 'reviewed' | 'locked';
  reviewer: string | null;
  reviewedAt: string | null;
}

export interface IntegrationConfig {
  smartsheet: { enabled: boolean; reportIds: Record<string, string> };
  microsoft365: { outlook: boolean; teams: boolean };
  readAi: boolean;
  lucid: boolean;
}

export interface AppState {
  brand: BrandConfig;
  team: TeamMember[];
  guardrails: GuardrailConfig;
  templates: TemplateStatus[];
  integrations: IntegrationConfig;
  bundleVersion: number;
  currentScreen: Screen;
}

export type Screen = 'dashboard' | 'brand' | 'team' | 'guardrails' | 'templates' | 'integrations' | 'export';
