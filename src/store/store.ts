import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { AppState, BrandConfig, GuardrailConfig, IntegrationConfig, Screen, TeamMember, TemplateStatus } from './types';

const DEFAULT_TEMPLATES: TemplateStatus[] = [
  { id: '1', name: 'SOW - Fixed Fee', filename: 'template-sow-fixed.docx', status: 'not-reviewed', reviewer: null, reviewedAt: null },
  { id: '2', name: 'SOW - T&M', filename: 'template-sow-tm.docx', status: 'not-reviewed', reviewer: null, reviewedAt: null },
  { id: '3', name: 'Change Order', filename: 'template-change-order.docx', status: 'not-reviewed', reviewer: null, reviewedAt: null },
  { id: '4', name: 'One-Pager', filename: 'template-onepager.pptx', status: 'not-reviewed', reviewer: null, reviewedAt: null },
  { id: '5', name: 'Deck', filename: 'template-deck.pptx', status: 'not-reviewed', reviewer: null, reviewedAt: null },
  { id: '6', name: 'Deployment Package', filename: 'deployment-package.spec.md', status: 'not-reviewed', reviewer: null, reviewedAt: null },
];

interface Actions {
  setBrand: (brand: Partial<BrandConfig>) => void;
  addTeamMember: (member: TeamMember) => void;
  updateTeamMember: (id: string, updates: Partial<TeamMember>) => void;
  removeTeamMember: (id: string) => void;
  setGuardrails: (guardrails: Partial<GuardrailConfig>) => void;
  setTemplateStatus: (id: string, status: TemplateStatus['status'], reviewer?: string) => void;
  setIntegrations: (integrations: Partial<IntegrationConfig>) => void;
  setScreen: (screen: Screen) => void;
  getExportData: () => object;
}

export const useStore = create<AppState & Actions>()(
  persist(
    (set, get) => ({
      brand: {
        company: '',
        short: '',
        prefix: '',
        org: '',
        brandColor: '#1F3864',
        logo: null,
        logoFilename: null,
      },
      team: [],
      guardrails: {
        guardTools: { emailSend: true, calendarWrite: true, smartsheetWrite: true, teamsPost: true, nsDelete: true },
        guardNetwork: { enabled: true, allowedHosts: [] },
        guardGit: { enabled: true, protectedBranches: ['main', 'master'], forcePush: false },
        guardAuth: true,
        guardWorkspace: true,
        guardClients: true,
        auditLog: true,
      },
      templates: DEFAULT_TEMPLATES,
      integrations: {
        smartsheet: { enabled: false, reportIds: {} },
        microsoft365: { outlook: false, teams: false },
        readAi: false,
        lucid: false,
      },
      bundleVersion: 1,
      currentScreen: 'dashboard',

      setBrand: (brand) => set((s) => ({ brand: { ...s.brand, ...brand } })),

      addTeamMember: (member) => set((s) => ({ team: [...s.team, member] })),

      updateTeamMember: (id, updates) => set((s) => ({
        team: s.team.map((m) => m.id === id ? { ...m, ...updates } : m),
      })),

      removeTeamMember: (id) => set((s) => ({ team: s.team.filter((m) => m.id !== id) })),

      setGuardrails: (guardrails) => set((s) => ({
        guardrails: { ...s.guardrails, ...guardrails },
      })),

      setTemplateStatus: (id, status, reviewer) => set((s) => ({
        templates: s.templates.map((t) => t.id === id ? {
          ...t, status, reviewer: reviewer ?? t.reviewer,
          reviewedAt: status !== 'not-reviewed' ? new Date().toISOString() : null,
        } : t),
      })),

      setIntegrations: (integrations) => set((s) => ({
        integrations: { ...s.integrations, ...integrations },
      })),

      setScreen: (screen) => set({ currentScreen: screen }),

      getExportData: () => {
        const s = get();
        return {
          version: s.bundleVersion,
          exportedAt: new Date().toISOString(),
          brand: { company: s.brand.company, short: s.brand.short, prefix: s.brand.prefix, org: s.brand.org, brandColor: s.brand.brandColor },
          team: s.team.map(({ id: _, ...rest }) => rest),
          guardrails: s.guardrails,
          templates: s.templates.map(({ id: _, ...rest }) => rest),
          integrations: s.integrations,
        };
      },
    }),
    { name: 'atlas-admin-store' }
  )
);
